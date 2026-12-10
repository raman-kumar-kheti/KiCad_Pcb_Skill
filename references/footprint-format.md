# Footprint library format (`.pretty/*.kicad_mod`)

KiCad footprint libraries are directories ending in `.pretty` containing one `.kicad_mod` S-expression file per footprint (`(footprint "Name" (version 20221018) ...)`).

## Standard layers in a footprint
- `F.Cu` / `B.Cu` (plus `*.Paste`, `*.Mask`) — SMD pads (`smd`) or through-hole pads (`thru_hole` across `*.Cu` & `*.Mask`).
- `F.SilkS` — assembly outline, pin-1 indicator, `REF**` reference text (never place silkscreen over exposed copper pads).
- `F.Fab` — nominal body outline and `${REFERENCE}` / value.
- `F.CrtYd` — courtyard boundary (`0.05 mm` stroke, typically `0.25 mm` margin around body/pads, `0.50 mm` for large/BGA parts).

## Verification
- Use `footprint create` and `footprint inspect` (`footprints.py`) to load the generated `.kicad_mod` back through `pcbnew.FootprintLoad` and verify pad count, numbers, shapes, and positions.
- Use `component match` (`components.py`) to verify exact pin-number-to-pad-number parity between symbol and footprint before layout.
- Open in Footprint Editor (`app open-tool --spec '{"tool":"footprint"}'`) and capture a screenshot when visually checking custom packages.
