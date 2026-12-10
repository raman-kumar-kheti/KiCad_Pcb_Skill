# Symbol library format (`.kicad_sym`)

KiCad 7 symbol libraries store S-expressions `(kicad_symbol_lib (version 20220914) ...)`.

## Symbol anatomy
- Outer `(symbol "Name" (in_bom yes) (on_board yes) ...)` with properties:
  `Reference`, `Value`, `Footprint`, `Datasheet`, `ki_keywords`, `ki_description`, `ki_fp_filters`.
- Optional inheritance: `(symbol "Child" (extends "Parent") ...)` (when embedding into `.kicad_sch` `(lib_symbols ...)`, `schematic.py` preserves or resolves inherited definitions).
- Graphical sub-symbol: `(symbol "Name_0_1" (rectangle ...) (polyline ...) ...)`.
- Pin sub-symbol: `(symbol "Name_1_1" (pin <type> <style> (at x y angle) (length l) (name "N") (number "1")) ...)`.

## Electrical pin types & rules
- Valid electrical types: `input`, `output`, `bidirectional`, `tri_state`, `passive`, `free`, `unspecified`, `power_in`, `power_out`, `open_collector`, `open_emitter`, `no_connect`.
- Pin numbers must be **unique** across a symbol (`symbols.py` rejects duplicates).
- Pin grid should align to **1.27 mm (50 mil)** or **2.54 mm (100 mil)** for clean schematic wiring.
- Never invent pinouts or pad numbers; record datasheet source in symbol metadata or project provenance.
