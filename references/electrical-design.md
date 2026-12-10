# Electrical design rules and component architecture

All component choices, pin assignments, and circuit topologies must come from the user's requirements and verified datasheets—never from hardcoded chip defaults.

## 1. Power-stage component ordering ("what goes after what")
Design power distribution as an ordered chain from source to load:
1. **Input connector / terminal** (DC barrel, USB, screw terminal, AC mains inlet) with clear polarity/line markings.
2. **Overcurrent protection (Fuse / PTC resettable polyfuse)**: Placed immediately after the input terminal (and strictly on the **Line/Hot** side for AC inputs).
3. **Surge / transient / reverse-polarity protection**:
   - DC: Series Schottky diode or P-MOSFET reverse-polarity protection; **TVS diode** across input rails for ESD/surge clamping.
   - AC mains: **MOV (varistor)** across L–N after the fuse, plus X/Y safety capacitors as required.
4. **Input filtering**: Ferrite bead / common-mode choke + small ceramic bypass (`100 nF`) before bulk storage.
5. **Bulk input capacitor**: Electrolytic/tantalum/ceramic reservoir cap sized for ripple current and voltage rating (`>= 1.5×–2×` working DC voltage).
6. **Voltage conversion / regulation**: Linear regulator (LDO) or switching converter (buck/boost) with datasheet-specified feedback resistors, inductor, catch diode, and compensation/boot capacitors.
7. **Output bulk capacitor**: Matched to regulator stability requirements (check LDO ESR limits and ceramic DC-bias derating).
8. **Local IC decoupling**: Place `100 nF` (plus `1 µF`–`10 µF` where specified) ceramic capacitors as close as physically possible to **every** IC power pin pair.

## 2. General electronic component selection & placement rules
- **Resistors**: Verify power dissipation (`I²R` or `V²/R`, derate by `>= 2×`), tolerance (`1%` for feedback/sensing/ADC dividers, `5%` for pull-ups/LEDs), and voltage rating (important in AC/HV dividers—chain multiple resistors in series when needed).
- **Capacitors**: Verify dielectric (`C0G/NP0` for timing/crystals/filters, `X7R/X5R` for decoupling, never `Y5V` for critical values) and voltage derating (`>= 2×` rated voltage for MLCCs to preserve capacitance under DC bias).
- **Inductors & Ferrites**: Verify saturation current (`I_sat > peak current + margin`), RMS current (`I_rms`), and DCR. Never route sensitive signals under unshielded inductor fields.
- **Diodes & Protection**: Add **flyback / freewheeling diodes** directly across inductive loads (relays, solenoids, DC motors). Select TVS standoff voltage above max normal rail and clamp voltage below downstream IC abs-max.
- **Transistors (MOSFETs / BJTs)**: Add gate series resistors (`10–100 Ω`) to damp ringing and gate pull-down resistors (`10–100 kΩ`) so gates never float at power-up/reset. Size `R_DS(on)` and package for thermal dissipation.
- **Crystals & Oscillators**: Match load capacitors (`C_L1`, `C_L2`) using `C_L = (C1*C2)/(C1+C2) + C_stray` (`~3–5 pF` stray). Keep traces short and symmetrical.
- **Connectors & Headers**: Check pin numbering, mating orientation (vertical vs right-angle), mechanical keying/shrouding, and current rating per pin. Keep high-current and sensitive analog pins separated by ground pins where possible.
- **Optocouplers & Relays**: Use for galvanic isolation between low-voltage control logic and AC/high-voltage loads. Keep primary/secondary nets strictly separated in schematic and PCB.

## 3. DC and AC electrical rules
- **DC rail & logic-level integrity**: Never tie incompatible voltage domains directly together without level shifting or open-drain compatibility checks. Keep pull-ups (`I2C`, reset, enable, boot/mode pins) referenced to the target IC's I/O rail.
- **Return paths & grounding**: Every signal has a return current. Keep high-current DC switching loops (`SW`, `VIN`, `GND`) and AC loops compact; separate noisy motor/relay/SMPS ground returns from sensitive analog/ADC sensor grounds, joining at a single star/reference point.
- **AC mains safety**: Require fuse on Line, galvanic isolation (isolated converter/transformer + optocoupler/relay), double/reinforced clearance & creepage, and explicit safety ratings on all mains-connected passives (X1/X2, Y1/Y2 capacitors, surge resistors).

## 4. Electrical Rule Check (ERC) discipline
- Verify every pin electrical type (`power_in`, `power_out`, `bidirectional`, `input`, `output`, `passive`, `no_connect`).
- Place `no_connect` markers only on pins intentionally left unconnected per datasheet.
- Place `PWR_FLAG` **only** where external power enters from passive connector pins to feed `power_in` pins.
- Never mask ERC errors by connecting unrelated pins or abusing `PWR_FLAG` on undriven internal signals.
- On KiCad 7 (`cli_erc: false`), run `validate erc-gui` or Schematic Editor → Inspect → Electrical Rules Checker and inspect all errors and warnings before PCB layout.
