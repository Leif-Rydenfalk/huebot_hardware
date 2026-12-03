# Maker FAQ

[Project](../readme.md) · [Build guide](BUILD_GUIDE.md) · [Origins](../UPSTREAM.md)

## What is Huebot?

A small two-legged walking robot duck: Pollen Robotics' Microduck body with our own head for the Arduino UNO Q, our own head board, a camera, a ToF sensor and audio, on 15 Feetech HD-1910 bus servos.

## Do I need to train a model before building?

No. We run Pollen Robotics' published Microduck walking policy and check it in MuJoCo with our parts and masses.

## Can I explore without a robot?

Yes. The [simulation](../rl/sim/README.md) runs the walk, stand and sit checks with our meshes.

## Is this a ready-to-use product or a kit?

Today it is an open hardware design in prototype. See the [roadmap](../ROADMAP.md) for what is proven on hardware.

## Arduino or Radxa?

The production head uses the Arduino UNO Q. A Radxa Zero 3W path is designed on paper and is the next compute option; see [roadmap §3](../ROADMAP.md#3-radxa--arduino-uno-q-path).

## Can I use Microduck software or policies unchanged?

Not without checking. Our servos, head, masses and wiring differ from the upstream robot. See [compatibility](../UPSTREAM.md#compatibility-is-a-separate-question).

## Can I change the shell or actuator?

Yes, within the license. Re-check fit, mass, cable lengths and the walk simulation after any change, and record it as a new revision.

## Can I sell a build or use it commercially?

Not under CC BY-NC-SA 4.0. See [LICENSING.md](../LICENSING.md).
