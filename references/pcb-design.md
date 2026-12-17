# PCB layout, optimization, and safety engineering

Design rules, component placement, copper geometry, and verification apply generically to any PCB requested by the user.

## 1. Board setup & layer stackup
- **Standard 2-layer (`1.6 mm` FR-4)**: Route signals/components primarily on `F.Cu`, keep `B.Cu` as an uninterrupted ground reference plane (with local jumper crossings only where unavoidable), and pour `GND` on `F.Cu`/`B.Cu` stitched with GND vias.
- **4-layer (`F.Cu / In1.Cu / In2.Cu / B.Cu`)**: Use when high-density routing, controlled impedance, or noisy mixed-signal/RF circuits require dedicated continuous `GND` (`In1.Cu`) and power (`In2.Cu`) planes.
- **Outline (`Edge.Cuts`)**: Always define a closed, non-zero-area polygon (rounded corners recommended, `1.5–3.0 mm` radius) before placement and DRC.
- **Minimum fab baseline** (verify against target fab house): `0.20 mm` min trace (`0.25 mm` signal default), `0.15–0.20 mm` min clearance, `0.60 mm` via / `0.30 mm` drill, `0.30 mm` copper-to-edge clearance.

## 2. SMD vs THT & component placement rules
- **SMD vs THT selection**:
  - Prefer **SMD** (`0603`/`0805` passives, SOIC/QFN/SOT) for compact size, lower parasitic inductance, and automated assembly; keep all SMD parts on one side (`F.Cu`) when single-sided reflow is desired.
  - Prefer **THT** for high-mechanical-stress parts (terminal blocks, heavy connectors, tall electrolytic caps, large power inductors, relays, tactile switches, pin headers).
- **Orientation ("face" & polarity) and positioning**:
  - Align polarized components (diodes, polarized caps, LEDs, ICs) in consistent orientations (`Pin 1` / cathode markers clearly visible on `F.SilkS`, never hidden under component bodies).
  - Place **bypass/decoupling caps** directly next to IC `VCC`/`GND` pins with short, wide traces to pads/vias.
  - Place **connectors and right-angle headers** along board edges, oriented outward with body/mating clearance respected against `Edge.Cuts`, mounting holes, and neighboring parts.
  - Keep **heat-generating parts** (LDOs, power MOSFETs, power resistors) away from temperature sensors, crystals, and electrolytic capacitors; add thermal copper pours and stitching vias.
  - Place **crystals** right next to MCU/IC oscillator pins with a ground guard ring/pour underneath and no high-speed signals crossing nearby.

## 3. Mounting holes, fiducials, text, and logos
- **Mounting holes**: Use `MountingHole` footprints sized to hardware (`M2 = 2.2 mm`, `M2.5 = 2.7 mm`, `M3 = 3.2 mm` drill). Keep copper, vias, and components outside the **screw head / standoff diameter** (e.g. `6–7 mm` keepout around an `M3` hole), and choose `NPTH` (isolated) vs `MountingHole_Pad` (chassis/GND-connected) deliberately.
- **Fiducials**: For SMD PCBA, place 3 asymmetrical global fiducials (`1.0 mm` bare copper pad, `2.0 mm` solder mask opening) near board corners, `>= 5 mm` from edges.
- **Board name, component, footprint & pin labels (`PCB.text` / `PCB.label_footprint_pins`)**:
  - Add board title, revision, date, and clear **component, footprint, and pinout labels** on `F.SilkS` / `B.SilkS` so anyone reading the physical board or inspecting the layout knows the exact function of every part and pin without guessing.
  - Label **every connector, pin header, terminal block, jumper, and test point** pin-by-pin (e.g. `VIN`, `GND`, `+3V3`, `TX`, `RX`, `SDA`, `SCL`, `ADC1`) and mark **Pin 1 / polarity (`+`, `-`, `A`, `K`, chamfer/dot)** visibly outside every IC, diode, LED, and polarized capacitor body.
  - Keep silkscreen text height `>= 0.8–1.0 mm`, thickness `>= 0.15 mm`, and strictly clear of exposed pads, solder mask openings, vias, and `Edge.Cuts`.
- **Adding logos (`PCB.logo_from_image` / `PCB.polygon` / `bitmap2component`)**:
  - Convert user-supplied monochrome/PNG logos with `PCB.logo_from_image(path, at, width_mm, layer='F.SilkS')` or KiCad's `bitmap2component` into a footprint/polygon on `F.SilkS`, `B.SilkS`, or bare copper/mask. Keep logos outside pad/courtyard zones.

## 4. DC current & AC / high-voltage safety PCB design
### DC high-current trace sizing (1 oz / `35 µm` copper, `10 °C` rise approximate IPC-2221 external baseline)
- `~1 A`: `>= 0.30 mm` (`12 mil`)
- `~2 A`: `>= 0.80 mm` (`32 mil`)
- `~3 A`: `>= 1.40 mm` (`55 mil`)
- `~5 A`: `>= 2.80 mm` (`110 mil`)
- Above `3–5 A`: Prefer **wide copper pours/polygons** on both layers stitched with multiple vias (`0.3–0.4 mm` drill), or `2 oz` (`70 µm`) copper, and avoid thermal bottlenecks at pads.

### AC mains & high-voltage safety rules
- Enforce strict **clearance** (air) and **creepage** (PCB surface) per working/peak voltage (typical conservative mains `230–250 VAC` baseline: `>= 3.0 mm` basic, `>= 6.0–8.0 mm` reinforced isolation between primary mains and SELV low-voltage secondary).
- Add **milled isolation slots** (`Edge.Cuts` cutouts) under optocouplers, relays, or across high-voltage gaps to increase creepage distance where spacing is tight.
- Keep **no copper pours, no traces, no vias, and no silkscreen** inside the isolation barrier.
- Widen mains traces (`L`/`N`), round sharp `90°` corners at high voltage (`45°` or arcs), and add clear `"CAUTION HIGH VOLTAGE"` silkscreen warnings on the mains side.

## 5. Optimized PCB & completion workflow
1. Place connectors, mounting holes, and mechanical constraints first.
2. Group functional blocks (power, analog, digital, RF, I/O) to minimize trace lengths and cross-talk.
3. Route critical nets first (power loops, clocks, differential pairs, sensitive analog), then general I/O; use `45°` bends and clean via transitions.
4. Add `GND` copper pours (`PCB.zone` + `PCB.fill()`), verify no isolated copper islands remain, and stitch layers with GND vias.
5. Verify **zero courtyard overlaps**, **zero netlist mismatches (`validate parity`)**, **zero unconnected pads**, and **zero DRC errors (`validate drc`)**.
6. Present a clear **component, footprint, and pin-mapping summary** in standard electrical terminology (`Reference`, `Value`, `Footprint`, and `Pin # -> Net / Signal Function`) so the final PCB outcome is unambiguous.
7. Politely ask the user for confirmation before generating Gerber/manufacturing files (unless already requested); once confirmed, generate Gerbers & drills and visually inspect both the PCB (`refresh` / `svg`) and Gerber layers (`gerbview`).
