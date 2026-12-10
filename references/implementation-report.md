# Implementation report and capability matrix

## Environment inspected
- **OS**: Ubuntu Linux (`Linux-6.8.0-138-generic-x86_64-with-glibc2.39`)
- **Python**: `/usr/bin/python3` (`3.12.3`)
- **Installed KiCad**: `7.0.11` (`kicad`, `kicad-cli`, `pcbnew`, `eeschema`, `/usr/lib/python3/dist-packages/pcbnew.py`, `/usr/share/kicad/symbols`, `/usr/share/kicad/footprints`)
- **Optional tools**: `xdotool`, `xwininfo`, `import` (ImageMagick), `bwrap`, `PIL`, `gi` (AT-SPI bindings present when desktop/session allows); `ngspice`, `freerouting`, `wmctrl`, `kipy` not installed on this host.

## Implemented & verified capabilities
| Domain | Mechanism used | Status on KiCad 7.0.11 | Notes |
|---|---|---|---|
| Diagnostics (`doctor`) | `kicad-cli`, `pcbnew`, `/proc`, env | Verified | Probes binaries, modules, processes, IPC sockets, X11/Wayland |
| Project lifecycle (`project`) | JSON/S-expression files + ZIP | Verified | Create, inspect, configure, rename (updates schematic instances), duplicate, move, archive/import |
| Schematic engine (`schematic`) | AST S-expression (`sexpr.py`) | Verified | Place, properties, transform/rotate with pin math, wire, junction/label/power/no_connect, sheets, safe atomic save |
| Custom symbols & footprints | S-expression + `pcbnew.FootprintLoad` | Verified | Create/rename symbols, create/inspect footprints, pin-to-pad parity matching (`components.match`) |
| PCB layout (`pcb`) | Native `pcbnew` Python bindings | Verified | Outlines, footprints, tracks, vias, zones/keepouts, `ZONE_FILLER`, inspect, atomic save + readback |
| DRC (`validate drc`) | `pcbnew.WriteDRCReport` (`native_worker.py`) | Verified | Full C++ DRC report parsing; seeds template `fp-lib-table` if user config is absent/read-only |
| Netlist & parity (`validate parity`) | `kicad-cli sch export netlist` + `pcbnew` | Verified | XML netlist extraction & 100% pad-net parity comparison |
| Manufacturing exports (`export`) | `kicad-cli` + CSV BOM + manifest | Verified | Gerbers, Excellon drill, position CSV, schematic/PCB PDF, SVG, STEP, SHA-256 manifest |
| Backup & recovery (`checkpoint`/`restore`) | File snapshots + JSONL + request cache | Verified | Idempotency keys (`--request-id`), lock guards, safe restore with authorization |
| Hybrid refresh (`refresh`) | IPC → GUI save/close/reopen + zoom-fit | Implemented | Unit/logic covered; live GUI execution requires reachable X11/XWayland desktop |
| KiCad 9+ IPC (`ipc`) | `kicad-python==0.3.0` | Inspected / version-gated | No KiCad 9+ IPC server on KiCad 7 host; gated cleanly with `Unsupported` |
| Simulation (`simulate`) | SPICE `.cir` + `ngspice` parser | Parser verified / `ngspice` skipped | Executes real `ngspice` when installed; rejects incomplete outputs |
| GUI automation & screenshots | `xdotool`, AT-SPI (`gi`), ImageMagick `import` | Desktop-dependent | Works on reachable X11/XWayland sessions; blocked inside isolated headless sandboxes or pure Wayland without XWayland |

## Known limitations
1. **KiCad 7 has no native IPC server**: Live programmatic moves without restarting the editor use either the KiPython in-process bridge (`app legacy-move` / `import-session`, X11/XWayland required) or safe save-close-reopen (`refresh`).
2. **KiCad 7 CLI lacks `sch erc` and `pcb drc`**: DRC is covered headlessly via `pcbnew.WriteDRCReport`; ERC uses GUI automation (`validate erc-gui`) or manual KiCad Schematic Editor inspection.
3. **Wayland / sandbox restrictions**: In headless terminals or Wayland sessions without reachable X11/XWayland (`DISPLAY`), GUI launch/refresh/window screenshots report `Unsupported` instead of bypassing OS security.
4. **Freerouting & ngspice**: Optional external dependencies; skipped/reported cleanly when absent.

## Invocation
```bash
/usr/bin/python3 /path/to/kicad-engineering/scripts/kicadctl.py --project /path/to/project doctor
/usr/bin/python3 /path/to/kicad-engineering/scripts/kicadctl.py --project /path/to/project refresh --file board.kicad_pcb
```
