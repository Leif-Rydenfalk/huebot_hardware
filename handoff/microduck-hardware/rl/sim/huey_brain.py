"""huey_brain.py -- the always-on behaviour loop. One state machine, several neural nets.

Leif, 2026-10-05 02:27: "He should balance, he should be intelligent. He should walk around, move
around. Why is he limp all the time? It should act like an animal. Constantly run neural
simulations... Merge multiple neural sim together." and "I want to see constant movement. I want to
see it run around and do stuff, not just be lying there."

WHAT THIS FILE IS. It decides, every 20 ms, WHICH trained net drives the servos and WHAT it is
asked for. It holds no MuJoCo, no servo bus and no ONNX session, so the identical decisions run in
simulation and on the board; the harness around it supplies the senses and takes the joint targets.

THE STATES, and what moves between them (every threshold is in Config, logged with every run):

    FALLEN  -- tilt over fallen_tilt_deg for fall_confirm_s, or the harness said so at t=0.
               Runs a get-up net at zero command. Never gives up: after getup_timeout_s it swaps to
               the OTHER get-up net and counts the attempt. velstand gets up in 0.68 s in sim under
               HD-1910 limits, roulade in 1.40 s, so a swap is a real second opinion, not a retry.
    RISING  -- a get-up net is running and the duck is not up yet. Same net selection as FALLEN;
               the two are one phase split so the log says whether he had ever been up.
    BALANCE -- upright. velstand at zero command, which is its standing slot. Held balance_s before
               he is allowed to wander, and returned to whenever he wobbles.
    WANDER  -- the walking net with a command that changes every few seconds the way an animal
               pottering about changes its mind: potter, turn, scoot, pause. The head looks around
               on its own clock.

    anything -> FALLEN  when tilt > fallen_tilt_deg for fall_confirm_s
    WANDER   -> BALANCE when tilt > wobble_tilt_deg for wobble_confirm_s
    RISING   -> BALANCE when upright for up_hold_s
    BALANCE  -> WANDER  after balance_s upright

"MERGE MULTIPLE NEURAL SIM TOGETHER", honestly. Four nets, three slots, one at a time plus a
cross-fade. Averaging the outputs of two policies trained separately is not a merge, it is a third
policy nobody trained; what is defensible is switching by state and blending the JOINT TARGETS over
blend_s so no switch ever shows up as a step. Two things make a switch clean:

  1. the target is cross-faded from the pose that was being held at the instant of the switch, so
     the servos never see a jump and the robot is never torqued off between nets;
  2. the incoming net is handed a last_action consistent with that pose -- last_action is BY
     DEFINITION the action that produced the current target, so it is recomputed as
     (held_target - home) / action_scale rather than inherited from a net that was driving a
     different behaviour. All four nets here share our home pose and action_scale 1.0 (measured
     2026-10-05 off their ONNX metadata), so this is exact.

NOT IN THIS FILE, on purpose: anything that can stop the robot. Heat, voltage and STOP belong to
the harness that owns the bus, because this file cannot measure them and must never be the reason
Huey goes limp.

Self-test: `python3 sim/huey_brain.py --selftest` drives the machine with synthetic tilt traces and
fails loud if any transition does not fire. It needs no MuJoCo and no hardware.
"""
import argparse
import json
import math
import random
from dataclasses import dataclass, field, asdict

FALLEN, RISING, BALANCE, WANDER = "FALLEN", "RISING", "BALANCE", "WANDER"

# slot -> the ONNX under sim/policies that fills it. The harness loads these; the brain only names them.
SLOT_FILES = {
    "getup_a": "velstand.onnx",          # Pollen, Apache-2.0. 0.68 s from the side under HD-1910 limits
    "getup_b": "roulade.onnx",           # Pollen, Apache-2.0. 1.40 s, a different strategy, not a retry
    "balance": "velstand.onnx",          # its own walk slot at zero command is the standing behaviour
    "walk": "BEST_alpha_walking.onnx",   # Pollen, Apache-2.0. the gait Huey has walked on
}
HEAD_KEYS = ("neck_pitch", "head_pitch", "head_yaw", "head_roll")


@dataclass
class Config:
    # --- what counts as down, wobbly, up -----------------------------------------------------
    fallen_tilt_deg: float = 45.0     # Leif's brief. tilt = max(|roll|, |pitch|)
    fall_confirm_s: float = 0.25      # a single noisy IMU sample is not a fall
    wobble_tilt_deg: float = 25.0     # stop wandering and balance
    wobble_confirm_s: float = 0.20
    upright_tilt_deg: float = 20.0    # getup_probe.UP_TILT, the same bar the policy videos used
    upright_z_m: float = 0.105        # getup_probe.UP_Z. Only used when the harness can measure it
    up_hold_s: float = 0.40           # upright this long before he is called up
    # --- how long each phase lasts -----------------------------------------------------------
    getup_timeout_s: float = 4.0      # then try the other get-up net. Never gives up
    balance_s: float = 3.0            # balance before wandering, and after every recovery
    blend_s: float = 0.30             # cross-fade of joint targets on a net switch
    # --- the wandering --------------------------------------------------------------------
    whim_min_s: float = 2.0           # how long one idea lasts
    whim_max_s: float = 5.0
    # BEST_alpha_walking stands still up to 0.22 m/s and walks from 0.23; turning in place does
    # nothing at 0.5 rad/s, 0.26 rad/s actual at 1.0, 0.74 at 1.5 (measured in sim by .40, 2026-10-05).
    # Pollen's runtime sends up to 0.4 m/s and 1.5 rad/s. The old 0.08-0.20 potter never moved him.
    vx_potter: tuple = (0.25, 0.30)
    vx_scoot: tuple = (0.30, 0.40)
    wz_potter: float = 0.40           # rad/s, either way
    wz_turn: tuple = (1.2, 1.5)
    head_yaw_max: float = 0.5         # rad, the look-around amplitude
    head_pitch_max: float = 0.35
    warmup_s: float = 0.4             # zero command when a walk starts, as run_policy does


@dataclass
class Decision:
    t: float
    state: str
    slot: str
    twist: tuple = (0.0, 0.0, 0.0)
    head: tuple = (0.0, 0.0, 0.0, 0.0)
    whim: str = ""
    blend_w: float = 1.0
    attempt: int = 0
    reason: str = ""


@dataclass
class Transition:
    t: float
    frm: str
    to: str
    slot_from: str
    slot_to: str
    why: str
    tilt_deg: float
    trunk_z_m: float = None
    attempt: int = 0


class Brain:
    """Senses in, (state, slot, command) out, plus a cross-fade for the joint targets.

    The harness calls, once per control tick:
        d = brain.decide(t, tilt_deg, trunk_z)          # trunk_z None on the board: tilt alone
        ... build the obs with d.twist / d.head and brain.last_action[d.slot] ...
        ctrl = brain.commit(t, raw_ctrl_from_the_net)   # cross-faded, and remembered as the held pose
    """

    def __init__(self, cfg=None, seed=0, start_state=None, home=None, action_scale=1.0,
                 disabled=()):
        self.cfg = cfg or Config()
        # Slot names this brain will never switch TO. A net can be bad for the hardware rather than
        # bad at its job, and then it belongs off the menu by name rather than quietly unloaded.
        self.disabled = set(disabled)
        if self.disabled - set(SLOT_FILES):
            raise ValueError("no such slot: %s (slots are %s)"
                             % (sorted(self.disabled - set(SLOT_FILES)), sorted(SLOT_FILES)))
        self.rng = random.Random(seed)
        self.seed = seed
        self.home = None if home is None else list(home)
        self.action_scale = float(action_scale)
        self.state = start_state or FALLEN
        self.slot = "getup_a" if self.state in (FALLEN, RISING) else "balance"
        if self.slot in self.disabled:
            raise ValueError("the slot this brain would START in (%s) is disabled; disabling it "
                             "would leave nothing to run" % self.slot)
        self.t_state = 0.0            # when the current state began
        self.t_slot = 0.0             # when the current net took over (the cross-fade clock)
        self.attempt = 0              # get-up attempts since the last time he was up
        self.ever_up = False
        self.last_action = {k: None for k in SLOT_FILES}   # per net; None = seed it on activation
        self.held = None              # the joint target at the instant of the last switch
        self.ctrl = None              # the last target this brain handed out
        self.transitions = []
        self.counts = {FALLEN: 0.0, RISING: 0.0, BALANCE: 0.0, WANDER: 0.0}
        self._down_for = 0.0
        self._wobble_for = 0.0
        self._up_for = 0.0
        self._t_prev = None
        self._whim_until = -1.0
        self._whim = "pause"
        self._whim_twist = (0.0, 0.0, 0.0)
        self._whim_head = (0.0, 0.0, 0.0, 0.0)
        self._t_walk0 = 0.0           # when the current wander began, for the warm-up

    # ---- the state machine ------------------------------------------------------------------
    def decide(self, t, tilt_deg, trunk_z=None):
        c = self.cfg
        dt = 0.0 if self._t_prev is None else max(0.0, t - self._t_prev)
        self._t_prev = t
        self.counts[self.state] = self.counts.get(self.state, 0.0) + dt
        up_now = tilt_deg < c.upright_tilt_deg and (trunk_z is None or trunk_z > c.upright_z_m)
        self._down_for = self._down_for + dt if tilt_deg > c.fallen_tilt_deg else 0.0
        self._wobble_for = self._wobble_for + dt if tilt_deg > c.wobble_tilt_deg else 0.0
        self._up_for = self._up_for + dt if up_now else 0.0
        reason = ""

        if self._down_for >= c.fall_confirm_s and self.state not in (FALLEN, RISING):
            self._go(t, FALLEN, "getup_a", "tilt %.0f deg > %.0f for %.2f s"
                     % (tilt_deg, c.fallen_tilt_deg, self._down_for), tilt_deg, trunk_z)
            self.attempt = 0
        elif self.state in (FALLEN, RISING):
            if self.state == FALLEN and self._up_for > 0:
                self._go(t, RISING, self.slot, "off the ground", tilt_deg, trunk_z)
            if self._up_for >= c.up_hold_s:
                self.ever_up = True
                self.attempt = 0
                self._go(t, BALANCE, "balance", "upright %.2f s (tilt %.0f deg)" % (self._up_for, tilt_deg),
                         tilt_deg, trunk_z)
            elif t - self.t_slot >= c.getup_timeout_s:
                nxt = "getup_b" if self.slot == "getup_a" else "getup_a"
                if nxt in self.disabled:
                    # A disabled net is never switched to, and the alternation does NOT silently
                    # fall back to retrying the current one under a message that says it is trying
                    # something else. Measured 2026-10-05: roulade pulls the rail to 4.5-5.0 V and
                    # holds it there for about eleven seconds, and 75 % of the night's confirmed
                    # corrupt reads landed under 5.0 V against a 35 % baseline. Running it is how
                    # the bus gets corrupted, so it can be taken off the menu by name.
                    self.attempt += 1
                    self._switch(t, self.slot, tilt_deg=tilt_deg,
                                 why="%s did not get him up in %.1f s; %s is DISABLED, so staying on "
                                     "%s (attempt %d)"
                                     % (SLOT_FILES[self.slot], c.getup_timeout_s, SLOT_FILES[nxt],
                                        SLOT_FILES[self.slot], self.attempt + 1))
                    if self.state == FALLEN:
                        self.state, self.t_state = RISING, t
                else:
                    self.attempt += 1
                    self._switch(t, nxt, tilt_deg=tilt_deg,
                                 why="%s did not get him up in %.1f s; trying %s (attempt %d)"
                                     % (SLOT_FILES[self.slot], c.getup_timeout_s, SLOT_FILES[nxt],
                                        self.attempt + 1))
                    if self.state == FALLEN:
                        self.state, self.t_state = RISING, t
        elif self.state == BALANCE:
            if self._wobble_for >= c.wobble_confirm_s:
                self._wobble_for = 0.0          # already balancing; stay, and restart the clock
                reason = "wobbling at %.0f deg, holding balance" % tilt_deg
            elif t - self.t_state >= c.balance_s and up_now:
                self._go(t, WANDER, "walk", "balanced %.1f s, going for a wander" % (t - self.t_state),
                         tilt_deg, trunk_z)
                self._t_walk0 = t
                self._whim_until = -1.0
        elif self.state == WANDER:
            if self._wobble_for >= c.wobble_confirm_s:
                self._go(t, BALANCE, "balance", "tilt %.0f deg > %.0f for %.2f s"
                         % (tilt_deg, c.wobble_tilt_deg, self._wobble_for), tilt_deg, trunk_z)
                self._wobble_for = 0.0

        twist, head, whim = (0.0, 0.0, 0.0), self._idle_head(t), ""
        if self.state == WANDER:
            twist, head, whim = self._wander(t)
            if t - self._t_walk0 < c.warmup_s:
                twist = (0.0, 0.0, 0.0)
        d = Decision(t=round(t, 4), state=self.state, slot=self.slot, twist=twist, head=head, whim=whim,
                     blend_w=self.blend_w(t), attempt=self.attempt, reason=reason)
        return d

    def _go(self, t, state, slot, why, tilt_deg, trunk_z):
        tr = Transition(t=round(t, 3), frm=self.state, to=state, slot_from=SLOT_FILES[self.slot],
                        slot_to=SLOT_FILES[slot], why=why, tilt_deg=round(float(tilt_deg), 1),
                        trunk_z_m=None if trunk_z is None else round(float(trunk_z), 4), attempt=self.attempt)
        self.transitions.append(tr)
        self.state, self.t_state = state, t
        if slot != self.slot:
            self._switch(t, slot, why, log=False)

    def _switch(self, t, slot, why, log=True, tilt_deg=None):
        """Hand the servos over to another net without letting go of them.

        tilt_deg was hardcoded to NaN here, so every net-switch transition recorded "we changed
        net" without the one number that says whether it was working. Measured on alive3b: all
        four transitions came back tilt_deg NaN while the console was printing 80.0 and 85.1 deg
        for the same moments. The caller knows the tilt -- it is the argument the whole decision
        was made from -- so it is passed in. NaN stays the value when nobody knows, which is the
        case this field exists to be honest about.
        """
        if log:
            self.transitions.append(Transition(t=round(t, 3), frm=self.state, to=self.state,
                                               slot_from=SLOT_FILES[self.slot], slot_to=SLOT_FILES[slot],
                                               why=why,
                                               tilt_deg=float("nan") if tilt_deg is None else float(tilt_deg),
                                               attempt=self.attempt))
        self.slot, self.t_slot = slot, t
        self.held = None if self.ctrl is None else list(self.ctrl)
        # the incoming net is told what it is already holding, in its own action units
        if self.held is not None and self.home is not None:
            self.last_action[slot] = [(h - p) / self.action_scale for h, p in zip(self.held, self.home)]

    def blend_w(self, t):
        if self.held is None:
            return 1.0
        if self.cfg.blend_s <= 0:
            return 1.0
        return min(1.0, max(0.0, (t - self.t_slot) / self.cfg.blend_s))

    def commit(self, t, raw_ctrl):
        """raw_ctrl is what the active net asked for. Returns what the servos are actually given:
        the cross-fade out of the pose that was held when the net changed. Also remembers it, which
        is what makes the NEXT switch seamless."""
        w = self.blend_w(t)
        if self.held is None or w >= 1.0:
            out = list(raw_ctrl)
            if w >= 1.0:
                self.held = None
        else:
            out = [h + w * (r - h) for h, r in zip(self.held, raw_ctrl)]
        self.ctrl = list(out)
        return out

    # ---- the wandering ------------------------------------------------------------------------
    def _idle_head(self, t):
        """A slow breath on the neck so a standing duck is never a statue. Amplitude is small enough
        that it cannot move the centre of mass anywhere interesting (0.04 rad, 2.3 deg)."""
        return (0.04 * math.sin(2 * math.pi * t / 6.0), 0.03 * math.sin(2 * math.pi * t / 7.3), 0.0, 0.0)

    def _wander(self, t):
        c = self.cfg
        if t >= self._whim_until:
            self._whim = self.rng.choices(["potter", "turn", "scoot", "pause"], weights=[5, 3, 2, 2])[0]
            self._whim_until = t + self.rng.uniform(c.whim_min_s, c.whim_max_s)
            s = self.rng.choice([-1.0, 1.0])
            if self._whim == "potter":
                self._whim_twist = (self.rng.uniform(*c.vx_potter), 0.0,
                                    self.rng.uniform(-c.wz_potter, c.wz_potter))
            elif self._whim == "turn":
                self._whim_twist = (0.05, 0.0, s * self.rng.uniform(*c.wz_turn))
            elif self._whim == "scoot":
                self._whim_twist = (self.rng.uniform(*c.vx_scoot), 0.0, self.rng.uniform(-0.15, 0.15))
            else:
                self._whim_twist = (0.0, 0.0, 0.0)
            yaw = self.rng.uniform(-c.head_yaw_max, c.head_yaw_max) if self._whim != "turn" \
                else s * c.head_yaw_max * 0.8            # he looks where he is turning
            self._whim_head = (self.rng.uniform(-0.1, 0.25), self.rng.uniform(-c.head_pitch_max, c.head_pitch_max),
                               yaw, 0.0)
        head = self._whim_head
        if self._whim == "pause":                        # paused: look around instead of walking
            head = (head[0], head[1], head[2] + 0.25 * math.sin(2 * math.pi * (t - self._whim_until) / 3.0), 0.0)
        return self._whim_twist, head, self._whim

    # ---- reporting ------------------------------------------------------------------------------
    def transitions_jsonl(self):
        return "".join(json.dumps(asdict(x)) + "\n" for x in self.transitions)

    def report(self):
        return {"seed": self.seed, "config": asdict(self.cfg), "slot_files": dict(SLOT_FILES),
                "state_seconds": {k: round(v, 2) for k, v in self.counts.items()},
                "transitions": len(self.transitions), "getup_attempts": self.attempt,
                "ever_up": self.ever_up, "end_state": self.state, "end_slot": SLOT_FILES[self.slot]}


# ---------------------------------------------------------------------------------------------
def selftest(cfg=None):
    """Synthetic tilt traces, no MuJoCo and no hardware. Every transition in the docstring has to
    fire, and each check was watched to fail before it was kept.

    `cfg` exists so the checks can be broken on purpose: tests/test_huey_brain.py hands in a
    deliberately wrong Config (never swap get-up nets, no cross-fade, a wobble bar above the fall
    bar, ...) and requires this to come back non-zero for each one. A check that cannot go red is
    a decoration."""
    cfg = cfg or Config()
    dt = 0.02
    fails = []

    def drive(brain, tilts, zs=None, t0=0.0):
        """Feed a tilt trace; return the states seen, in order, with no repeats."""
        seen, t = [], t0
        for k, tl in enumerate(tilts):
            z = None if zs is None else zs[k]
            d = brain.decide(t, tl, z)
            brain.commit(t, [0.0] * 14)
            if not seen or seen[-1] != d.state:
                seen.append(d.state)
            t += dt
        return seen, t

    # 1. fallen -> first net gets him up -> balance -> wander
    b = Brain(cfg, seed=1, home=[0.0] * 14)
    up = [8.0] * int(12.0 / dt)
    seen, _ = drive(b, [90.0] * int(0.5 / dt) + up, [0.03] * int(0.5 / dt) + [0.12] * len(up))
    if seen != [FALLEN, RISING, BALANCE, WANDER]:
        fails.append("1 getup->balance->wander: saw %s" % seen)
    if b.attempt != 0:
        fails.append("1 should not have needed a second net: attempt %d" % b.attempt)

    # 2. the first get-up net fails: the other one is tried, and it never gives up
    b = Brain(cfg, seed=2, home=[0.0] * 14)
    drive(b, [90.0] * int(14.0 / dt), [0.03] * int(14.0 / dt))
    swaps = [x for x in b.transitions if x.slot_from != x.slot_to]
    if b.attempt < 3:
        fails.append("2 only %d get-up attempts in 14 s (timeout %.1f s)" % (b.attempt, cfg.getup_timeout_s))
    if len({x.slot_to for x in swaps}) < 2:
        fails.append("2 never tried the other get-up net: %s" % [x.slot_to for x in swaps])
    if b.state not in (FALLEN, RISING):
        fails.append("2 gave up and left FALLEN: %s" % b.state)

    # 3. a wobble while wandering goes back to balance, and a fall goes all the way down
    b = Brain(cfg, seed=3, home=[0.0] * 14)
    _, t = drive(b, [8.0] * int(9.0 / dt), [0.12] * int(9.0 / dt))
    if b.state != WANDER:
        fails.append("3 not wandering after 9 s upright: %s" % b.state)
    seen, t = drive(b, [32.0] * int(0.5 / dt), [0.11] * int(0.5 / dt), t)
    if b.state != BALANCE:
        fails.append("3 a 32 deg wobble did not return to balance: %s" % b.state)
    seen, t = drive(b, [80.0] * int(0.6 / dt), [0.04] * int(0.6 / dt), t)
    if b.state not in (FALLEN, RISING):
        fails.append("3 an 80 deg tilt did not become a fall: %s" % b.state)

    # 4. a single bad sample is not a fall
    b = Brain(cfg, seed=4, home=[0.0] * 14)
    drive(b, [8.0] * int(9.0 / dt), [0.12] * int(9.0 / dt))
    before = b.state
    drive(b, [90.0] * 3 + [8.0] * 50, [0.12] * 53, 9.0)
    if before == WANDER and b.state == FALLEN:
        fails.append("4 three bad samples (0.06 s) were taken for a fall")

    # 4b. a DISABLED net is never switched to, and the refusal is not silent
    # Measured 2026-10-05: roulade holds the rail at 4.5-5.0 V for about eleven seconds and 75 % of
    # the night's confirmed corrupt reads landed under 5.0 V against a 35 % baseline. A net can be
    # bad for the hardware rather than bad at its job, and then it comes off the menu BY NAME.
    b = Brain(cfg, seed=41, home=[0.0] * 14, disabled=["getup_b"])
    fallen = [80.0] * int((cfg.getup_timeout_s * 3 + 2.0) / dt)
    drive(b, fallen, [0.02] * len(fallen))
    if b.slot != "getup_a":
        fails.append("4b the brain switched to %s with getup_b disabled" % b.slot)
    if any(tr.slot_to == SLOT_FILES["getup_b"] for tr in b.transitions):
        fails.append("4b a transition named roulade as its destination while it was disabled")
    if b.attempt < 1:
        fails.append("4b the get-up timeout stopped counting attempts when the other net was off")
    if not any("DISABLED" in (tr.why or "") for tr in b.transitions):
        fails.append("4b nothing in the record says a net was refused; a silent refusal is a bug")
    # ...and with nothing disabled, the SAME trace must reach roulade, or 4b proves nothing
    b2 = Brain(cfg, seed=41, home=[0.0] * 14)
    drive(b2, fallen, [0.02] * len(fallen))
    if not any(tr.slot_to == SLOT_FILES["getup_b"] for tr in b2.transitions):
        fails.append("4b CONTROL: the same trace never reached roulade even without the disable, "
                     "so 4b is not testing anything")
    # a slot name that does not exist is refused, not ignored
    try:
        Brain(cfg, seed=42, home=[0.0] * 14, disabled=["getup_c"])
        fails.append("4b a nonexistent slot name was accepted as a disable")
    except ValueError:
        pass
    # disabling the slot the brain would start in leaves nothing to run, and says so
    try:
        Brain(cfg, seed=43, home=[0.0] * 14, disabled=["getup_a"])
        fails.append("4b disabling the starting slot was accepted, leaving nothing to run")
    except ValueError:
        pass

    # 5. the cross-fade: no step on a switch, and it finishes in blend_s
    b = Brain(cfg, seed=5, home=[0.0] * 14)
    b.ctrl = [1.0] * 14
    b._switch(10.0, "walk", "test")
    mid = b.commit(10.0 + cfg.blend_s / 2, [0.0] * 14)
    end = b.commit(10.0 + cfg.blend_s, [0.0] * 14)
    if not (0.4 < mid[0] < 0.6):
        fails.append("5 half way through the blend the target was %.3f, expected ~0.5" % mid[0])
    if abs(end[0]) > 1e-9:
        fails.append("5 the blend did not finish in %.2f s: %.3f" % (cfg.blend_s, end[0]))
    if b.last_action["walk"] is None or abs(b.last_action["walk"][0] - 1.0) > 1e-9:
        fails.append("5 the incoming net was not told what it was holding: %s" % (b.last_action["walk"],))

    # 6. the wander really changes its mind, and stays inside the commanded envelope
    b = Brain(cfg, seed=6, home=[0.0] * 14)
    drive(b, [8.0] * int(6.0 / dt), [0.12] * int(6.0 / dt))
    whims, vxs, wzs, t = set(), [], [], 6.0
    for _ in range(int(60.0 / dt)):
        d = b.decide(t, 8.0, 0.12)
        b.commit(t, [0.0] * 14)
        whims.add(d.whim)
        vxs.append(d.twist[0])
        wzs.append(abs(d.twist[2]))
        t += dt
    if len(whims - {""}) < 3:
        fails.append("6 only %s ideas in 60 s of wandering" % sorted(whims))
    # HARD numbers, not cfg's own: a bar read out of the thing being tested always agrees with it.
    # 0.40 m/s and 1.5 rad/s are Pollen's runtime maxima for the walk net; past either it is out of
    # its band. Below 0.23 m/s it stands still, so a wander that never reaches that is a stand.
    if max(vxs) > 0.40 or min(vxs) < 0.0:
        fails.append("6 vx left the walk policy's band: %.3f..%.3f m/s" % (min(vxs), max(vxs)))
    if max(vxs) < 0.23:
        fails.append("6 vx never reached the walk net's 0.23 m/s threshold: max %.3f" % max(vxs))
    if max(wzs) > 1.5:
        fails.append("6 wz left the walk policy's band: %.3f rad/s" % max(wzs))

    # 7. the board has no trunk height: tilt alone must still work
    b = Brain(cfg, seed=7, home=[0.0] * 14)
    seen, _ = drive(b, [90.0] * int(0.5 / dt) + [8.0] * int(9.0 / dt))
    if seen != [FALLEN, RISING, BALANCE, WANDER]:
        fails.append("7 tilt-only (no trunk z) did not reach the wander: %s" % seen)

    for f in fails:
        print("FAIL", f)
    print("huey_brain selftest: %d checks, %d FAIL" % (7, len(fails)))
    return 1 if fails else 0


def break_on_purpose():
    """Break the brain seven ways and require the self-test to go red for each. Run it after any
    change to a threshold or a transition: a self-test that passes a brain which never gets up is
    worth nothing."""
    import contextlib
    import io
    breaks = [
        ("never swaps get-up nets", dict(getup_timeout_s=999.0)),
        ("no cross-fade on a switch", dict(blend_s=0.0)),
        ("one bad IMU sample is a fall", dict(fall_confirm_s=0.0)),
        ("never leaves balance for a wander", dict(balance_s=999.0)),
        ("wobble bar above the fall bar", dict(wobble_tilt_deg=99.0)),
        ("upright bar unreachable: never gets up", dict(upright_tilt_deg=0.5)),
        ("commands far outside the walk band", dict(vx_scoot=(0.9, 1.2), wz_turn=(3.0, 4.0))),
        ("wander too slow to walk (the old caps)", dict(vx_potter=(0.08, 0.20), vx_scoot=(0.20, 0.22))),
    ]
    bad = []
    for label, kw in breaks:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = selftest(Config(**kw))
        first = next((l for l in buf.getvalue().splitlines() if l.startswith("FAIL")), "")
        print("%-42s %s   %s" % (label, "RED (good)" if rc else "GREEN -- NO TEETH", first[:90]))
        if not rc:
            bad.append(label)
    print("break-on-purpose: %d of %d broken brains were caught" % (len(breaks) - len(bad), len(breaks)))
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--break-on-purpose", action="store_true",
                    help="run the self-test against seven deliberately broken brains; each must go red")
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(selftest())
    if a.break_on_purpose:
        raise SystemExit(break_on_purpose())
    raise SystemExit(ap.print_help())
