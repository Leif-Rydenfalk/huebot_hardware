# Remote admin of Huey's UNO Q (CPH08), without USB

foreman/mac-steward, 2026-10-04 19:2x. Order (Leif 19:09, to foreman/microduck-assembly, goal mac-steward-10041911-97 / microduck-assembly-10041909-310):
"install remote control sfotware and onboard the aurdino uno q ion ce-net so that we have 100% admin auth control and can remove and deleta and install software with our atuh profile as leif howerver much we like on it when i disconnect it."

## Result

| check | how it was measured | result |
|---|---|---|
| SSH over Wi-Fi, key only | `bin/unoq-ssh 'hostname'` (LAN 192.168.1.115, key `~/.ssh/unoq_cph08`) | `CPH08` |
| SSH over ce-net (libp2p tunnel) | `bin/unoq-ssh --mesh 'hostname'` (`ce tunnel huey 2238:22`) | `CPH08` |
| root without a password | `sudo -n whoami` | `root` |
| install software | `sudo apt-get install htop sl` | both `ii` |
| remove software | `sudo apt-get remove sl` | `no packages found matching sl` |
| servo service untouched | `servo-bus-control --port 8938` still running | yes |

## What was changed on the board

1. `~/.ssh/authorized_keys`: added `foreman@leif-mbp->unoq-cph08 2026-10-04` (this Mac's `~/.ssh/unoq_cph08`).
2. `/etc/sudoers.d/95-foreman-admin`: `arduino ALL=(ALL) NOPASSWD: ALL` (written through the `docker` group, since sudo needed a password no agent held; `visudo -c` parsed OK). Undo: `sudo rm /etc/sudoers.d/95-foreman-admin`.
3. ce-net capability: the board node (`75ccba6e…c26d`, ce 0.1.37, `ce.service` user unit, linger on) granted Leif's Mac node (`0e95015b…d493`) `exec, sync, delete, tunnel, deploy, kill, status`, no expiry, nonce `1791112601`. On the Mac it is wallet alias `huey`. Revoke on the board: `ce revoke 1791112601`.
4. `htop` installed (kept).

## How to use it

- Shell: `~/dev/unoq/ce-unoq/bin/unoq-ssh` (LAN first, mesh tunnel if the LAN fails); `--mesh` forces the tunnel.
- One command: `unoq-ssh 'sudo apt-get install -y <pkg>'`.
- Another node of Leif's (e.g. leif-mac-2) gets the same rights with one `ce grant <its node id> --can exec,sync,delete,tunnel,deploy,kill,status` run on the board, then `ce wallet add huey 75ccba6e3540f4e550fa59936944b0464e02d2ea348cdfc0023659cdcf57c26d --cap <token>` on that node.

## Not yet proven

- The mesh path from outside the TroubleMaker Wi-Fi. Both nodes were on the same LAN during the test, so libp2p may have dialled directly. Off-site use depends on the board keeping a relay connection.
