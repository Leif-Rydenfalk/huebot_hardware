#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""unoq_policy_timing.py -- how long one walking-policy inference takes, and the loop budget on the UNO Q.

    PY=/Applications/FreeCAD.app/Contents/Resources/bin/python
    $PY sim/unoq_policy_timing.py [--n 10000]      -> out/sim/unoq/timing.json

Goal microduck-assembly-10031525-84 (Leif 2026-10-03 15:25). Written by foreman/microduck-assembly.7.

What it does:
  1. Reads BEST_alpha_walking.onnx: layer shapes, parameters, multiply-accumulates (MACs) per inference.
  2. If `adb devices` lists a board, says so (on-board run is the next step; not wired here because the
     board has been off USB since 2026-10-02 12:35). Otherwise times on THIS Mac:
       a. onnxruntime CPU, 1 intra-op thread, 1 inter-op thread, N inferences on realistic observations
       b. the same network as plain numpy float32 (no runtime overhead), N inferences
     Both MEASURED on the Mac, per-call wall time with time.perf_counter_ns.
  3. Scales to one Cortex-A53 core at 2.0 GHz with two independent routes (ESTIMATE, sources in the JSON):
       route A: per-core speed ratio Apple M1 Firestorm / Cortex-A53 2.0 GHz, applied to the Mac p50/p99
       route B: bottom-up from the network: weight bytes / A53 DRAM stream bandwidth + MACs / A53 NEON rate
  4. Adds the servo bus: one bus_batch RouterBridge RPC (~7 ms round trip, MEASURED 2026-10-02 on the board,
     servo-bus-control/mcu/sketch/sketch.ino) carrying 14 position reads + 1 sync write at 1 Mbit/s, and
     compares the total against the 20 ms control period (50 Hz, from the policy loop in sim/common.py).
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

POLICY = os.path.join(common.POLICY_DIR, "BEST_alpha_walking.onnx")
OUT = os.path.join(common.OUT_DIR, "unoq")

# ---- route A: per-core ratio, Apple M1 (Firestorm 3.2 GHz) vs Cortex-A53 2.0 GHz -----------------------
# Geekbench 5 64-bit single-core: Apple M1 1742, Snapdragon 625 (8x Cortex-A53 2.0 GHz) 271 -> 6.4x
# (cpu-monkey.com/en/compare_cpu-qualcomm_snapdragon_625-vs-apple_m3, read 2026-10-03).
# Geekbench scores are mixed integer/float workloads; a small float32 GEMV on an in-order A53 with
# 64-bit NEON datapath does worse than its average, so the route uses 8x (central) and 20x (pessimistic).
RATIO_CENTRAL = 8.0
RATIO_PESSIMISTIC = 20.0
# ---- route B: bottom-up ---------------------------------------------------------------------------------
# Cortex-A53 NEON: 128-bit FMA issued over two cycles -> 4 fp32 FLOP/cycle peak, 8 GFLOP/s at 2.0 GHz
# (Arm Cortex-A53 TRM / software optimisation notes). A GEMV reaches 25-50 % of that -> 2-4 GFLOP/s.
A53_GFLOPS = (2.0, 4.0)
# QRB2210 L2 is shared by the cluster; 0.79 MB of fp32 weights is assumed NOT to stay cache resident,
# so each inference streams the weights from LPDDR4X. A53 single-core stream read 2-4 GB/s.
A53_STREAM_GBS = (2.0, 4.0)
# ---- servo bus ----------------------------------------------------------------------------------------
RPC_RTT_MS = 7.0           # one RouterBridge call Linux <-> STM32U585, MEASURED 2026-10-02 (sketch.ino header)
BAUD = 1_000_000           # HD-1910 bus, MEASURED 2026-10-02 (bringup-2026-10-02-unoq-bus/README.md)
BIT_PER_BYTE = 10          # 8N1
N_SERVOS = 14
READ_TX = 8                # FF FF id 04 02 38 04 chk : read 4 bytes from 56 (position + speed)
READ_RX = 6 + 4            # FF FF id len err p0 p1 s0 s1 chk
SYNC_WRITE = 8 + N_SERVOS * 3  # FF FF FE len 83 2A 02 + 14 x (id lo hi) + chk ; goal position only
RETURN_DELAY_US = (0, 500)  # Feetech return-delay register NOT read on our servos; 0 (STS default) .. 500 us
CONTROL_HZ = 1.0 / common.CTRL_DT


def network_shape():
    import onnxruntime as ort
    sess = ort.InferenceSession(POLICY, providers=["CPUExecutionProvider"])
    # layer sizes from the ONNX initializers, read without the onnx package: run a probe through the
    # graph is not enough, so read the shapes from the protobuf via onnx when present, else the known MLP
    try:
        import onnx
        from onnx import numpy_helper
        m = onnx.load(POLICY)
        inits = {i.name: numpy_helper.to_array(i) for i in m.graph.initializer}
        ops = [n.op_type for n in m.graph.node]
        weights = [(k, v) for k, v in inits.items() if k.startswith("mlp.") and k.endswith(".weight")]
        weights.sort(key=lambda kv: int(kv[0].split(".")[1]))
        layers = [list(v.shape[::-1]) for _, v in weights]     # [in, out]
        params = int(sum(v.size for v in inits.values()))
        mats = {k: v for k, v in inits.items()}
        source = "onnx initializers (MEASURED)"
    except ImportError:
        raise SystemExit("needs the onnx package: pip install --target <dir> onnx==1.16.2; PYTHONPATH=<dir>")
    macs = int(sum(i * o for i, o in layers))
    return dict(sess=sess, ops=ops, layers=layers, params=params, macs=macs, mats=mats, source=source,
                weight_bytes_fp32=int(sum(i * o + o for i, o in layers) * 4))


def numpy_policy(mats):
    mean = mats["obs_normalizer._mean"].astype(np.float32)
    div = [v for k, v in mats.items() if k.startswith("onnx::Div")][0].astype(np.float32)
    Ws = [(mats["mlp.%d.weight" % i].astype(np.float32), mats["mlp.%d.bias" % i].astype(np.float32)) for i in (0, 2, 4, 6)]

    def f(o):
        x = (o - mean) / div
        for j, (W, b) in enumerate(Ws):
            x = x @ W.T + b
            if j < 3:
                x = np.where(x > 0, x, np.expm1(x))     # ELU alpha 1
        return x
    return f


def realistic_obs(n, rng):
    """Observations taken from a recorded walk when one exists (out/sim/unoq/*_traj.npz or walk_*), else noise
    of the right scale. Timing of a dense MLP does not depend on values; this only keeps ELU branches honest."""
    for cand in ("walk_stock_traj.npz", "walk_ours_traj.npz"):
        p = os.path.join(common.OUT_DIR, cand)
        if os.path.exists(p):
            obs = np.load(p)["obs"].astype(np.float32)
            idx = rng.integers(0, len(obs), n)
            return obs[idx], os.path.relpath(p, common.ROOT)
    return (rng.standard_normal((n, common.OBS_SIZE)) * 0.3).astype(np.float32), "gaussian sigma 0.3"


def timeit(fn, X, warm=200):
    for i in range(warm):
        fn(X[i % len(X)])
    t = np.empty(len(X))
    pc = time.perf_counter_ns
    for i in range(len(X)):
        t0 = pc()
        fn(X[i])
        t[i] = pc() - t0
    t /= 1e6
    return {"n": len(X), "p50_ms": round(float(np.percentile(t, 50)), 4), "p99_ms": round(float(np.percentile(t, 99)), 4),
            "max_ms": round(float(t.max()), 4), "mean_ms": round(float(t.mean()), 4)}, t


def bus_budget():
    byte_us = BIT_PER_BYTE * 1e6 / BAUD
    reads = [N_SERVOS * ((READ_TX + READ_RX) * byte_us + rd) for rd in RETURN_DELAY_US]
    write = SYNC_WRITE * byte_us
    return {"rpc_round_trip_ms": RPC_RTT_MS, "rpc_source": "MEASURED 2026-10-02, servo-bus-control/mcu/sketch/sketch.ino header",
            "baud": BAUD, "reads_14_servos_ms": [round(r / 1000, 3) for r in reads],
            "sync_write_14_servos_ms": round(write / 1000, 3),
            "wire_note": "half duplex, echo heard on RX (URT-2); TX + reply counted in series per read; return delay register not read (0..500 us)",
            "total_bus_ms": [round(RPC_RTT_MS + (r + write) / 1000, 3) for r in reads]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10000)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(0)
    adb = subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout.strip().splitlines()[1:]
    board = [l for l in adb if l.strip()]
    net = network_shape()
    X, obs_src = realistic_obs(args.n, rng)
    sess = net["sess"]
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    so.inter_op_num_threads = 1
    sess = ort.InferenceSession(POLICY, so, providers=["CPUExecutionProvider"])
    iname, oname = sess.get_inputs()[0].name, sess.get_outputs()[0].name
    ort_fn = lambda o: sess.run([oname], {iname: o.reshape(1, -1)})  # noqa: E731
    npf = numpy_policy(net["mats"])
    # the two implementations must agree, or the numpy timing is of a different network
    diff = max(float(np.abs(ort_fn(X[i])[0][0] - npf(X[i])).max()) for i in range(50))
    assert diff < 1e-3, diff
    ort_stats, ort_t = timeit(ort_fn, X)
    np_stats, np_t = timeit(npf, X)
    np.save(os.path.join(OUT, "mac_ort_ms.npy"), ort_t)

    flops = 2 * net["macs"]
    routeA = {"central_ratio": RATIO_CENTRAL, "pessimistic_ratio": RATIO_PESSIMISTIC,
              "p50_ms": [round(ort_stats["p50_ms"] * r, 3) for r in (RATIO_CENTRAL, RATIO_PESSIMISTIC)],
              "p99_ms": [round(ort_stats["p99_ms"] * r, 3) for r in (RATIO_CENTRAL, RATIO_PESSIMISTIC)],
              "source": "Geekbench 5 64-bit single-core: Apple M1 1742 vs Snapdragon 625 (8x Cortex-A53 2.0 GHz) 271 = 6.4x (cpu-monkey.com compare pages, read 2026-10-03); 8x central, 20x pessimistic margin for GEMV on an in-order core"}
    compute_ms = sorted(flops / (g * 1e9) * 1e3 for g in A53_GFLOPS)            # [fast, slow]
    mem_ms = sorted(net["weight_bytes_fp32"] / (b * 1e9) * 1e3 for b in A53_STREAM_GBS)
    routeB = {"flops": flops, "a53_gflops": A53_GFLOPS, "compute_ms": [round(c, 3) for c in compute_ms],
              "weight_bytes": net["weight_bytes_fp32"], "a53_stream_GBs": A53_STREAM_GBS,
              "memory_ms": [round(m, 3) for m in mem_ms],
              # best: compute and memory overlap fully; worst: they add
              "bound_ms_range": [round(max(compute_ms[0], mem_ms[0]), 3), round(compute_ms[1] + mem_ms[1], 3)],
              "source": "A53 NEON 4 fp32 FLOP/cycle peak at 2.0 GHz, 25-50 % on GEMV; weights streamed from LPDDR4X at 2-4 GB/s; plus ORT call overhead x route-A ratio"}
    ort_overhead_mac = max(ort_stats["p50_ms"] - np_stats["p50_ms"], 0.0)
    routeB["plus_ort_overhead_ms"] = round(ort_overhead_mac * RATIO_PESSIMISTIC, 3)
    infer_worst = max(routeA["p99_ms"][1], routeB["bound_ms_range"][1] + routeB["plus_ort_overhead_ms"])
    bus = bus_budget()
    period = 1000.0 / CONTROL_HZ
    obs_build_ms = 0.2   # ESTIMATE: IMU read + 61-float assembly in Rust/Python on the A53, not measured
    loop_worst = infer_worst + bus["total_bus_ms"][1] + obs_build_ms
    loop_central = routeA["p50_ms"][0] + bus["total_bus_ms"][0] + obs_build_ms
    res = {
        "written_by": "foreman/microduck-assembly.7", "goal": "microduck-assembly-10031525-84",
        "policy": os.path.relpath(POLICY, common.ROOT), "ops": net["ops"], "layers_in_out": net["layers"],
        "params": net["params"], "macs": net["macs"], "flops": flops, "weight_bytes_fp32": net["weight_bytes_fp32"],
        "shape_source": net["source"], "control_hz": CONTROL_HZ, "period_ms": period,
        "board_on_usb": board, "board_run": "NOT RUN: adb devices empty" if not board else "board present, run on board next",
        "mac": {"cpu": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip(),
                "threads": 1, "obs_source": obs_src, "ort_vs_numpy_max_abs_diff": diff,
                "onnxruntime": ort_stats, "numpy": np_stats, "label": "MEASURED"},
        "a53_estimate": {"label": "ESTIMATE", "routeA_speed_ratio": routeA, "routeB_bottom_up": routeB,
                         "inference_worst_ms": round(infer_worst, 3)},
        "bus": dict(bus, label="rpc MEASURED, wire time CALCULATED from baud"),
        "loop": {"obs_build_ms_estimate": obs_build_ms, "central_ms": round(loop_central, 3),
                 "worst_ms": round(loop_worst, 3), "period_ms": period,
                 "headroom_worst_ms": round(period - loop_worst, 3), "fits": bool(loop_worst < period)},
    }
    json.dump(res, open(os.path.join(OUT, "timing.json"), "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("layers_in_out", "params", "macs", "board_run", "mac", "a53_estimate", "bus", "loop")}, indent=1))


if __name__ == "__main__":
    main()
