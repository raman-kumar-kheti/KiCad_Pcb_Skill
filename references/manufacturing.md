# Manufacturing exports and Gerber inspection

Use `kicadctl --project /project export <format> <document> --output <path>`.

## Confirmation before generating Gerbers
Unless the user explicitly requested manufacturing outputs upfront, **do not generate Gerber, drill, or manufacturing bundles automatically** when a PCB finishes. After layout, parity, and DRC/ERC verification are complete, politely ask the user for confirmation (e.g., *"The PCB design and checks are complete. Would you like me to generate the Gerber and manufacturing files?"*), and execute the export and `gerbview` inspection commands below only after the user confirms.

## 1. Generating manufacturing files
- **Gerbers**: `export gerbers board.kicad_pcb --output manufacturing/gerbers --layers F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,F.Paste,B.Paste,Edge.Cuts`
- **Drill files**: `export drill board.kicad_pcb --output manufacturing/drill` (Excellon `.drl`)
- **Pick-and-place (`pos`)**: `export pos board.kicad_pcb --output manufacturing/positions.csv`
- **BOM**: `export bom schematic.kicad_sch --output manufacturing/bom.csv`
- **Documentation**: `pdf`, `svg`, `step`, `netlist`
- **Full bundle**: `export manufacturing board.kicad_pcb --output manufacturing --schematic schematic.kicad_sch` (runs DRC, exports Gerbers, drill, positions, PDF, BOM, attempts ERC, and writes `manifest.json` with SHA-256 checksums and `engineering_release_verified`).

## 2. Opening and inspecting Gerber files (`gerbview`)
Never send Gerbers to fabrication without inspecting the actual exported output:
- **Open in KiCad GerbView GUI**:
  - Via skill: `app launch --file manufacturing/gerbers/board-F_Cu.gtl --spec '{"editor":"gerber"}'` (or open multiple layers via `gerbview manufacturing/gerbers/*.g* manufacturing/drill/*.drl`).
- **Headless visual check**:
  - Export board SVG/PDF (`export svg ...` / `export pdf ...`), rasterize if needed, and inspect images directly.
- **Gerber inspection checklist**:
  1. **Copper (`F.Cu`, `B.Cu`)**: Traces intact, proper clearances, filled ground planes present, no floating islands or acute acid traps.
  2. **Soldermask (`F.Mask`, `B.Mask`)**: Openings match SMD/THT pads; tented/untented vias match intent; fiducials have `2×` mask expansion.
  3. **Paste (`F.Paste`, `B.Paste`)**: Stencil openings present only on SMD pads (not THT holes or fiducials).
  4. **Silkscreen (`F.SilkS`, `B.SilkS`)**: Board name, revision, Pin-1 dots, and polarity marks readable (`>= 0.8 mm`) and never clipped by pads or `Edge.Cuts`.
  5. **Outline & Drills (`Edge.Cuts`, `.drl`)**: Closed continuous board outline, internal cutouts/slots present, drill hits centered inside pads and mounting holes.

## Release policy
- `manifest.json` sets `engineering_release_verified: true` **only** when both DRC and ERC pass.
- On KiCad 7 (where `kicad-cli sch erc` is absent), run GUI ERC (`validate erc-gui`) and verify before release.
- Never submit manufacturing orders automatically.
