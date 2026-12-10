# PCB format (`.kicad_pcb`)

KiCad PCB layouts use S-expressions (`kicad_pcb`, version `20221018` in KiCad 7).

## Key sections
- `(general (thickness 1.6))`, `(layers ...)` — copper layers (`F.Cu`, `B.Cu`, `In1.Cu`..`In30.Cu`), mask, paste, silkscreen (`F.SilkS`/`B.SilkS`), courtyard (`F.CrtYd`/`B.CrtYd`), `Edge.Cuts`.
- `(setup ...)` — design rules, pad-to-mask clearances, zone defaults.
- `(net N "NAME")` — net table (`0 ""` is unconnected).
- `(footprint "Lib:Name" (layer "F.Cu") (at x y angle) (fp_text reference ...) (pad ... (net N "NAME")) ...)`
- `(segment (start x1 y1) (end x2 y2) (width w) (layer "F.Cu") (net N))` — copper tracks.
- `(via (at x y) (size d) (drill dr) (layers "F.Cu" "B.Cu") (net N))` — vias.
- `(gr_line ... (layer "Edge.Cuts"))` / `(gr_arc ...)` — board outline & cutouts.
- `(zone (net N) (net_name "NAME") (layer "B.Cu") ... (polygon ...) (filled_polygon ...))` — copper pours and keepout rule areas.

## Access policy
- Prefer **KiCad 9+ IPC** (`ipc.py`) when connected to a live KiCad 9+ PCB editor.
- Prefer **native `pcbnew` Python bindings** (`pcb.py`) for offline edits, board creation, zone filling (`ZONE_FILLER`), and DRC (`WriteDRCReport`).
- Use **atomic save** (`PCB.save()`) with lock checks (`assert_closed`) so open GUI editors are never corrupted on disk.
