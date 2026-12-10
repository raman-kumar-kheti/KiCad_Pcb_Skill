# Visual verification workflow

Visual inspection supplements—never replaces—ERC, DRC, and netlist parity checks.

## Standard feedback loop
1. **Inspect structured state** (`schematic inspect`, `pcb inspect`).
2. **Capture before-state** (`screenshot --window <ID> --output artifacts/before.png`) or **refresh + capture** (`refresh --file board.kicad_pcb --spec '{"zoom_fit":true,"screenshot":"artifacts/after.png"}'`).
3. **Inspect the PNG directly** using the host agent's image-reading tool (`read_file` on the PNG path).
4. **Record structured review** (`visual review --file artifacts/after.png --spec '{"observations":"...","passed":true,"structured_evidence":[...]}'`).

## What to check visually
- **Schematics**: overlapping net/power labels, missing junctions on T-crossings, disconnected wire stubs, off-sheet elements.
- **PCBs**: overlapping footprints/courtyards, silkscreen over exposed pads or vias, edge connectors aligned with `Edge.Cuts`, antenna keepouts clear of copper/components, readable pin labels, filled ground pours.
- **Dialogs**: unexpected error or warning popups during GUI automation.

## Headless fallback
When X11/XWayland window capture is unavailable, export SVG/PDF with `kicad-cli pcb export svg` / `kicad-cli sch export pdf`, rasterize to PNG (e.g., `convert` or `pdftoppm`), inspect the PNG, and report clearly that the image is a headless render rather than a live GUI window capture.
