---
name: kicad-engineering
description: Universal KiCad electronics and PCB engineering skill to create, inspect, edit, route, validate, refresh live in KiCad, and export/inspect manufacturing files for any user-specified circuit or board. Use for schematic capture, custom symbols/footprints, SMD/THT layout, DC/AC safety design, simulation, Gerbers, and GerbView inspection.
license: MIT
compatibility: Linux with Python 3.10+ and local KiCad. CLI and pcbnew work headlessly; live operations need a reachable editor. Optional kicad-python, X11/XWayland, AT-SPI, ngspice, and Freerouting. No MCP or model API required.
---

# KiCad engineering

Use this package as tools for the existing agent. It is not a separate agent.
Resolve script paths relative to this file. Run `/usr/bin/python3 scripts/kicadctl.py`
directly. Always provide `--project /absolute/project/root`; distances are
**mm**, angles **degrees**.

## Engineering workflow

1. Establish requirements, electrical interfaces, supply/current limits, mechanical
   constraints, fabrication rules, and intended deliverables. Identify missing
   specifications rather than guessing part pinouts or dimensions.
2. Run `doctor` and inspect [capabilities](references/capabilities.md). Inspect the
   existing project, active windows, and component libraries before editing.
3. Choose supported native IPC first, then CLI, installed Python bindings,
   structured design files, and verified GUI controls. Use GUI directly for
   visual tools/dialogs. API presence alone is not integration evidence.
4. Make a `checkpoint`. Execute bounded operations, using `--request-id` for
   repeatable CLI invocations. Inspect interrupted operations before retrying.
5. Run `refresh` to sync/reopen the active KiCad editor and bring the changes
   into view (`--mode live` or `auto`). Inspect exact design data, capture
   screenshots, and **open the images with the host agent's image tool** when
   visual checking matters. Capture files alone do not constitute visual inspection.
6. Run ERC, DRC, netlist/PCB parity, and relevant dimensional checks. Correct the
   actual cause and rerun checks until verified. Never change rules, connect
   arbitrary pins, or exclude findings merely to obtain a pass.
7. Ensure every footprint on the board has clear silkscreen identification
   (reference designator, Pin-1 / polarity markers, and per-pin labels on
   connectors, headers, and key interfaces without overlapping pads or edges).
8. Save the project, refresh KiCad, and present a clear electrical outcome
   summary listing each component (`Reference`, `Value`, `Footprint`) and its
   pin-to-net/function mapping, verified results, backend used, and any
   remaining issues.
9. **Ask before generating Gerbers**: Unless the user already asked for
   manufacturing outputs, do **not** generate Gerbers/manufacturing bundles
   automatically. Once the PCB is complete and verified, politely ask the user
   if they would like Gerber/drill/manufacturing files generated, and run
   `export gerbers` / `export manufacturing` (plus `gerbview` inspection)
   only after they confirm. Examples are demonstrations, not
   production-certified designs.

## Protect existing work

- File mutations refuse KiCad locks and detected active editors. Save and close
  the affected editor before changing its files. Use `refresh.edit_and_reopen`
  for an explicit save/close/checkpoint/edit/reopen sequence. Never bypass these
  guards by deleting a lock without inspecting the owner and actual state.
- Ask before destructive changes to user work. `--approve-destructive` records
  existing authorization; it is not permission in itself. Generated test projects
  may be corrected within the task's existing scope.
- Preserve UUIDs, unknown AST nodes, net assignments, library definitions, and
  format versions. Use `sexpr.py`; do not edit complex design files with regex.
- Do not perform privileged installation or change OS permissions automatically.
  If Wayland blocks input/capture, report it and offer a normal X11/XWayland or
  user-authorized accessibility workflow. Never disable security controls.
- Serialize GUI work. Keep a GUI command running until it finishes; do not launch
  another UI workflow or steal its focus. On focus loss, inspect the stopped
  command and current design before continuing.
- No manufacturing ordering, external messages, cloud routing, or model API calls
  are part of this skill.

## Choose the relevant reference

- Commands, JSON batch schemas, setup: [CLI](references/cli-commands.md),
  [architecture](references/architecture.md), [Python API](references/python-api.md).
- IPC/live operations: [IPC](references/ipc-api.md),
  [GUI and refresh](references/gui-automation.md),
  [visual verification](references/visual-verification.md).
- Schematics/components: [schematic format](references/schematic-format.md),
  [symbol format](references/symbol-format.md),
  [footprint format](references/footprint-format.md),
  [electrical design](references/electrical-design.md).
- Boards: [PCB format](references/pcb-format.md),
  [PCB engineering](references/pcb-design.md), [routing](references/routing.md).
- Delivery: [manufacturing](references/manufacturing.md),
  [troubleshooting](references/troubleshooting.md),
  [tested support and limitations](references/implementation-report.md).

For an unfamiliar operation or newer KiCad version (7, 8, 9, 10+), probe
capabilities at runtime (`doctor`, `kicad-cli --help`, `inspect.signature`),
inspect installed KiCad libraries/bindings locally, and consult KiCad's
open-source codebase (`https://gitlab.com/kicad/code/kicad`, GitHub mirror
`https://github.com/KiCad/kicad-source-mirror`, `kicad-python`) and official
developer docs (`https://dev-docs.kicad.org/`) rather than guessing APIs.
Write a bounded custom script using the provided Python library when predefined
commands are insufficient. `run-script` uses bubblewrap; if its isolation is
unavailable, report that limitation and use the host agent's normal authorized
terminal sandbox explicitly, not a silent unrestricted fallback.
