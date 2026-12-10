# Command interface

Prefix examples with `python3 /skill/scripts/kicadctl.py --project /project`.
Global options precede the command. Outputs stay inside the project root;
`--spec` may read a supplied JSON specification elsewhere.

| Command | Purpose |
|---|---|
| `doctor`, `capabilities` | Versions, libraries, binaries, processes, sockets, display probes |
| `project create --name demo` | New project, schematic, board |
| `project inspect` | Discover documents/libraries |
| `project configure --file demo.kicad_pro --spec config.json` | Variables, net classes, board rules |
| `project rename --spec names.json` | Rename project files and schematic instances; destructive authorization required |
| `project duplicate/move --file source --output destination` | Source/destination under selected workspace boundary; move needs authorization |
| `project archive --output project.zip` | Closed project archive |
| `project import --file project.zip --output new-directory` | Traversal/symlink checked ZIP import |
| `schematic inspect/pins/create/apply --file demo.kicad_sch` | AST schematic work |
| `pcb inspect/create/apply/move/sync --file demo.kicad_pcb` | Native board work |
| `library search --spec query.json` | Search installed symbol/footprint libraries |
| `library register --file Demo.kicad_sym --name Demo --spec kind.json` | Project-local table entry |
| `symbol create/rename --file Demo.kicad_sym --spec symbol.json` | Explicit symbol definitions |
| `footprint create/inspect --file Demo.pretty/Part.kicad_mod --spec footprint.json` | Pad geometry and native readback |
| `component match --spec match.json` | Pin/pad number set comparison |
| `validate erc/drc/erc-gui/structure/parity file [--output report]` | Real rule checks or explicitly scoped structural/parity checks (omitting `--output` stores internal reports in agent scratch space) |
| `export FORMAT file --output destination` | Installed CLI exports, BOM, netlist, manufacturing |
| `route between/dsn/autoroute --file board --output destination --spec route.json` | Programmed path, DSN, external local router |
| `app launch --file document --spec editor.json` | Open/reuse manager/schematic/PCB/GerbView (`"editor":"gerber"`) |
| `app windows`, `app save-close --file document --window ID` | Window inventory, safe close |
| `app open-tool --window ID --spec tool.json` | Verified English GUI menu for 3D/editor/rules/library setup |
| `app legacy-move/import-session --file board --spec operation.json` | Visible KiCad 7/8 in-process native fallback |
| `gui tree/accessible/key/type/click/window` | Current control tree and verified UI primitives |
| `screenshot --window ID --output artifacts/state.png` | Window-only image plus metadata |
| `refresh --file demo.kicad_pcb [--spec refresh.json]` | Hybrid sync: IPC refresh, safe GUI save/close/reopen + zoom-fit + optional screenshot |
| `ipc inspect/move --file board --spec operation.json` | Inspected KiCad 9 adapter |
| `simulate circuit.cir --output run` | One .op/.dc/.ac/.tran analysis, actual ngspice |
| `checkpoint`, `restore ID` | Recoverable snapshots; restore needs authorization |
| `run-script operation.py --timeout 60` | OS-constrained custom Python |

`--mode headless` is the default. Batch mode defers refresh until the explicit
reopen. Live `pcb move` uses IPC; `app legacy-move` is the separately named
KiCad 7/8 GUI/native route. Unsupported modes fail instead of pretending to update
an editor. No automatic conversion of a disconnected IPC mutation into a file edit.

## JSON examples

Schematic `apply` takes an array. Arguments match Python method signatures:

```json
[
  {"op":"place","lib_id":"Device:R","reference":"R1","value":"1k","x":101.6,"y":76.2,"footprint":"Resistor_SMD:R_0805_2012Metric"},
  {"op":"wire","points":[[101.6,72.39],[91.44,72.39]]},
  {"op":"marker","kind":"label","x":91.44,"y":72.39,"text":"VCC"}
]
```

PCB `apply`:

```json
[
  {"op":"outline","points":[[50,50],[90,50],[90,80],[50,80]]},
  {"op":"add_footprint","lib_id":"Resistor_SMD:R_0805_2012Metric","reference":"R1","at":[60,60],"value":"1k","nets":{"1":"VCC","2":"SIGNAL"}},
  {"op":"track","net":"VCC","points":[[59.0875,60],[55,60]],"width":0.3}
]
```

Other specifications: rename `{"old":"demo","new":"controller"}`;
search `{"query":"ESP32","kind":"symbol","limit":10}`;
match `{"symbol_id":"Device:R","footprint_id":"Resistor_SMD:R_0805_2012Metric"}`;
move `{"reference":"R1","at":[65,55]}` offline, or
`{"reference":"R1","x":65,"y":55}` live;
session import `{"session":"artifacts/board.ses"}`;
launcher `{"editor":"schematic"}`; tool `{"tool":"3d"}`.

Every CLI response contains operation ID, success, backend, document, changed
objects, errors, warnings, artifacts, screenshots, verification, and recovery.
Exit 0 means the operation completed, 1 means execution failed, 2 means a rule
check found violations. Successful export does **not** mean the design is released.
Inspect `engineering_release_verified` and the underlying reports.
