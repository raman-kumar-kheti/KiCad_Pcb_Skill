# Routing workflows

## 1. Programmatic routing (`routing.route_between` / `PCB.track` / `PCB.via`)
- Use `route_between(board, ('R1', '2'), ('D1', '2'), waypoints=[...], width=0.25, layer='F.Cu')` for deterministic, short manual traces.
- `route_between` enforces that both endpoints already share a non-empty assigned net; it never creates dummy nets.
- Use `PCB.via` (`diameter=0.6`, `drill=0.3`) and `PCB.zone` + `PCB.fill()` for multi-layer transitions and ground/power planes.

## 2. Specctra DSN & Freerouting integration (`route dsn` / `route autoroute`)
- Export DSN via `route dsn --file board.kicad_pcb --output artifacts/board.dsn` (runs `pcbnew.ExportSpecctraDSN` in `native_worker.py` and optionally adds `clearance_margin_mm`).
- If a trusted local Freerouting JAR (`-de ... -do ...`) is installed and X11 is reachable, run `route autoroute` to produce `board.ses`.
- On KiCad 7/8, `pcbnew.ImportSpecctraSES` only operates on the active editor's in-process board. Import it via `app import-session` (live GUI KiPython bridge) or interactively via `File -> Import -> Specctra Session...`.

## 3. Mandatory post-routing verification
Never claim routing succeeded until BOTH pass:
- `validate parity` (`compare_netlist`)
- `validate drc` (`0` DRC violations, `0` unconnected pads)
