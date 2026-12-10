# Schematic format (`.kicad_sch`)

KiCad 7 schematics use S-expressions (`kicad_sch`, version `20221206` or `20230121` in KiCad 7/8).

## Key AST sections
- `(uuid ...)` — root sheet UUID (must match `.kicad_pro` `sheets` and each symbol's `(instances (project ... (path "/<uuid>" ...)))`).
- `(paper "A4"|"A3"|...)` and `(title_block ...)`.
- `(lib_symbols ...)` — embedded copies of every placed `(symbol "Lib:Name" ...)` definition.
- `(wire (pts (xy x1 y1) (xy x2 y2)) ...)` — electrical wires on the **50 mil (1.27 mm)** grid.
- `(junction (at x y) ...)` — required where a wire terminates on the middle of another wire (T-junction) or where 3+ wires meet.
- `(label "NET" (at x y rot) ...)` / `(global_label ...)` / `(hierarchical_label ...)`.
- `(no_connect (at x y) ...)` — suppresses unconnected-pin ERC warnings on intentional NCs.
- `(symbol (lib_id "Lib:Name") (at x y rot) ...)` — placed component instance.

## Coordinate system
- In symbol library coordinates (`.kicad_sym`), **`+Y` is UP**.
- In schematic sheet coordinates (`.kicad_sch`), **`+Y` is DOWN**.
- Therefore, a symbol pin at local `(px, py)` on an instance at `(sx, sy)` with `rot=0` sits at `(sx + px, sy - py)` on the sheet. `Schematic.pins(ref)` computes exact sheet coordinates after rotation/mirroring.

## Safe editing rules
- Always edit via `sexpr.py` / `Schematic` (`scripts/kicad_engineering/schematic.py`) to preserve UUIDs, `(lib_symbols ...)`, and unknown AST nodes.
- Never rewrite `.kicad_sch` with regex.
- Verify electrical connectivity after edits using `kicad-cli sch export netlist`.
