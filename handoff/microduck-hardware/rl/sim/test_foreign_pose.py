#!/usr/bin/env python3
"""test_foreign_pose.py -- a policy trained around a DIFFERENT home pose must bring its own.

Why this exists. Every number in the control loop is measured from a home pose: the obs carries
q - home, the ramp target is home, and the policy's action is added to home. Our three nets
(BEST_alpha_walking / stand / sitstand) were all trained around common.DEFAULT_POSE, so one array
served all three and nothing ever had to ask. The community exports do not: xgoduck_getup.onnx is
trained around hip pitch +-0.349 and ankle -+0.349 where ours are +-0.457924 and -+0.452984. Run it
against our pose and it is fed a 6 degree lie on four joints and then has its actions added to a base
it never saw -- which looks exactly like a net that jitters.

run_policy.Policy used to assert the pose matched and stop there, so the file could not be loaded at
all. It now always keeps the file's own pose (`default_pose`), says whether it differs (`foreign`),
and refuses only under strict=True -- which is still the default, so a file we ship as ours cannot
quietly drift. unoq_leg_real.load_policy() loads with strict=False and points POSE0 at whatever came
back; Runner.home and Runner.apply(base=) carry it into the obs and the action base.

These tests need neither onnxruntime nor mujoco: the ONNX session is a stub, and Runner.apply is
called against a stub self. That is on purpose -- they run on this Mac, not only on the robot.

    python3 sim/test_foreign_pose.py            # run them
    python3 sim/test_foreign_pose.py --bite     # break each guard on purpose; every one must go red

Signed: foreman/microduck-assembly.34.9.
"""
import os
import sys
import types
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

BITE = "--bite" in sys.argv

OURS = None   # filled from common.DEFAULT_POSE once run_policy is importable
XGO = None


def _stub_ort(joint_names, default_pose, action_scale="0.25", in_shape=(1, 61)):
    """An onnxruntime stand-in that answers exactly the four things Policy asks it."""
    md = {"joint_names": ",".join(joint_names),
          "default_joint_pos": ",".join("%.6f" % v for v in default_pose),
          "action_scale": action_scale}

    class _IO:
        def __init__(self, name, shape):
            self.name, self.shape = name, shape

    class _Meta:
        custom_metadata_map = md

    class _Sess:
        def __init__(self, *a, **k):
            pass

        def get_inputs(self):
            return [_IO("obs", list(in_shape))]

        def get_outputs(self):
            return [_IO("act", [1, len(joint_names)])]

        def get_modelmeta(self):
            return _Meta()

        def run(self, outs, feed):
            return [np.zeros((1, len(joint_names)), np.float32)]

    m = types.ModuleType("onnxruntime")
    m.SessionOptions = lambda: types.SimpleNamespace(intra_op_num_threads=0, inter_op_num_threads=0)
    m.InferenceSession = _Sess
    return m


def _policy(joint_names, default_pose, strict=True, **kw):
    import run_policy as RP
    saved = sys.modules.get("onnxruntime")
    sys.modules["onnxruntime"] = _stub_ort(joint_names, default_pose, **kw)
    try:
        return RP.Policy("/not/read/by/the/stub.onnx", strict=strict)
    finally:
        if saved is None:
            sys.modules.pop("onnxruntime", None)
        else:
            sys.modules["onnxruntime"] = saved


class ForeignPose(unittest.TestCase):
    def setUp(self):
        import run_policy as RP
        self.RP = RP
        self.names = list(RP.JOINT_NAMES)
        global OURS, XGO
        OURS = np.asarray(RP.DEFAULT_POSE, float)
        # The real xgoduck_getup.onnx home pose, in OUR joint order: hip pitch +-0.349, ankle -+0.349.
        XGO = OURS.copy()
        XGO[self.names.index("left_hip_pitch")] = -0.349
        XGO[self.names.index("right_hip_pitch")] = +0.349
        XGO[self.names.index("left_ankle")] = +0.349
        XGO[self.names.index("right_ankle")] = -0.349

    # --- what the loader reads -------------------------------------------------------------
    def test_our_own_net_is_not_foreign_and_keeps_its_pose(self):
        p = _policy(self.names, OURS)
        self.assertFalse(p.foreign)
        np.testing.assert_allclose(p.default_pose, OURS, atol=1e-5)

    def test_a_foreign_pose_is_refused_under_strict_which_is_the_default(self):
        with self.assertRaises(AssertionError):
            _policy(self.names, XGO)                      # strict defaults to True

    def test_a_foreign_pose_loads_when_asked_for_on_purpose_and_says_so(self):
        p = _policy(self.names, XGO, strict=False)
        self.assertTrue(p.foreign)
        np.testing.assert_allclose(p.default_pose, XGO, atol=1e-5)
        # and it really is a different pose: four joints moved, by 0.109 and 0.104 rad
        d = np.abs(np.asarray(p.default_pose, float) - OURS)
        self.assertEqual(int((d > 1e-3).sum()), 4)
        self.assertAlmostEqual(float(d.max()), 0.108924, places=4)

    def test_another_robot_is_still_refused_even_with_strict_off(self):
        other = ["joint_%d" % i for i in range(len(self.names))]
        with self.assertRaises(AssertionError):
            _policy(other, OURS, strict=False)

    def test_a_wrong_obs_width_is_still_refused_with_strict_off(self):
        with self.assertRaises(AssertionError):
            _policy(self.names, XGO, strict=False, in_shape=(1, 48))

    # --- what the control loop does with it ------------------------------------------------
    def _apply(self, base, action, scale=0.25):
        nj = len(self.names)
        me = types.SimpleNamespace(data=types.SimpleNamespace(ctrl=np.zeros(nj)),
                                   last_action=np.zeros(nj, np.float32))
        self.RP.Runner.apply(me, np.asarray(action, np.float32), scale, base=base)
        return me.data.ctrl.copy()

    def test_apply_with_no_base_still_means_our_pose(self):
        np.testing.assert_allclose(self._apply(None, np.zeros(len(self.names))), OURS, atol=1e-6)

    def test_apply_adds_the_action_to_the_base_it_was_given(self):
        a = np.zeros(len(self.names)); a[2] = 1.0
        got = self._apply(XGO, a)
        want = XGO.copy(); want[2] += 0.25
        np.testing.assert_allclose(got, want, atol=1e-6)

    def test_the_base_actually_changes_the_command_it_is_not_decoration(self):
        z = np.zeros(len(self.names))
        ours, xgo = self._apply(OURS, z), self._apply(XGO, z)
        self.assertGreater(float(np.abs(ours - xgo).max()), 0.1)

    def _obs(self, home, q):
        """Runner.obs against a stub self: no mujoco, no model, only the arrays it reads."""
        nj = len(self.names)
        d = types.SimpleNamespace(sensordata=np.zeros(3 + nj), qpos=np.asarray(q, float),
                                  qvel=np.zeros(nj))
        me = types.SimpleNamespace(
            mujoco=types.SimpleNamespace(mj_forward=lambda m, dd: None), model=None, data=d,
            gyro_adr=0, qpos_idx=list(range(nj)), qvel_idx=list(range(nj)),
            head_smooth=np.zeros(4, np.float32), head_target=np.zeros(4, np.float32),
            cmd=np.zeros(self.RP.CMD_SIZE, np.float32), last_action=np.zeros(nj, np.float32),
            home=np.asarray(home, np.float32),
            projected_gravity=lambda: np.zeros(3, np.float32))
        return self.RP.Runner.obs(me, (0.0, 0.0, 0.0))

    def test_the_obs_offset_follows_home_not_the_module_constant(self):
        """Standing AT the foreign home must read as zero error. Against our pose the same q is a
        lie on exactly the four joints xgo moved."""
        nj = len(self.names)
        o = self._obs(XGO, XGO)
        np.testing.assert_allclose(o[6:6 + nj], np.zeros(nj), atol=1e-6)
        o_ours = self._obs(OURS, XGO)
        self.assertEqual(int((np.abs(o_ours[6:6 + nj]) > 1e-3).sum()), 4)
        self.assertAlmostEqual(float(np.abs(o_ours[6:6 + nj]).max()), 0.108924, places=4)

    # --- the runner wires it up ------------------------------------------------------------
    def test_the_real_runner_has_a_loader_that_moves_POSE0(self):
        src = open(os.path.join(HERE, "unoq_leg_real.py")).read()
        self.assertIn("def load_policy(", src)
        self.assertIn("POSE0 = np.asarray(pol.default_pose, float)", src)
        self.assertIn("base=POSE0", src)
        self.assertIn("run.home = POSE0", src)

    def test_no_control_path_still_reads_the_module_default_pose(self):
        """Every control use of DEFAULT_POSE in the real runner must be POSE0 now. The two that may
        remain are the import and a comment, plus the calib writer's pollen_convention_count, which
        is about Pollen's count convention and is deliberately OUR pose."""
        src = open(os.path.join(HERE, "unoq_leg_real.py")).read().splitlines()
        bad = [(i + 1, ln.strip()) for i, ln in enumerate(src)
               if "DEFAULT_POSE" in ln
               and not ln.lstrip().startswith("#")
               and "from common import" not in ln
               and "pollen = int(round(" not in ln
               and "POSE0 = DEFAULT_POSE" not in ln]
        self.assertEqual(bad, [], "control code still measured from the module pose: %s" % bad)


BITES = {
    "strict no longer refuses a foreign pose":
        ("run_policy.py", "        if strict:\n            assert not self.foreign, dp\n", "        if strict:\n            pass\n"),
    "apply ignores the base it was given":
        ("run_policy.py", "self.data.ctrl[:] = (DEFAULT_POSE if base is None else base) + action * action_scale",
         "self.data.ctrl[:] = DEFAULT_POSE + action * action_scale"),
    "obs goes back to the module pose":
        ("run_policy.py", "- self.home,", "- DEFAULT_POSE,"),
    "the loader stops moving POSE0":
        ("unoq_leg_real.py", "    POSE0 = np.asarray(pol.default_pose, float)", "    POSE0 = POSE0"),
    "the joint-name refusal is dropped":
        ("run_policy.py", "        assert names == JOINT_NAMES, names", "        names = JOINT_NAMES"),
}


def bite():
    import subprocess
    print("breaking %d guards on purpose; every one must turn a test red\n" % len(BITES))
    red = 0
    for why, (fn, old, new) in BITES.items():
        p = os.path.join(HERE, fn)
        src = open(p).read()
        if src.count(old) != 1:
            print("  SKIP  %-45s (marker appears %d times in %s)" % (why, src.count(old), fn))
            continue
        open(p, "w").write(src.replace(old, new))
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                               capture_output=True, text=True, cwd=HERE)
        finally:
            open(p, "w").write(src)
        ok = r.returncode != 0
        red += ok
        print("  %s  %-45s %s" % ("RED " if ok else "GREEN", why,
                                  "caught" if ok else "NOT CAUGHT -- the test is decoration"))
    print("\n%d of %d breaks turned a test red" % (red, len(BITES)))
    return 0 if red == len(BITES) else 1


if __name__ == "__main__":
    if BITE:
        sys.exit(bite())
    unittest.main(verbosity=2)
