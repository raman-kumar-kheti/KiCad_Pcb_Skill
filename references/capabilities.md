# Capability matrix — research baseline, 2026-12-07

Observed host: Ubuntu, Python 3.12.3, KiCad CLI 7.0.11, pcbnew
7.0.11+dfsg-1build4. Symbol and footprint libraries are installed. Desktop
advertises Wayland and DISPLAY=:0; the execution sandbox cannot initially
connect to X11. No kipy, ngspice, Freerouting, wmctrl or pyatspi detected.

This matrix was written before the execution layer. Runtime probes override
version expectations; presence does not imply a successful integration test.

| Operation | KiCad 7 host | KiCad 8 | KiCad 9–10 | KiCad 11 documentation |
|---|---|---|---|---|
| Native IPC | Unavailable | Unavailable | Running PCB GUI | Adds schematic/headless support; not tested here |
| PCB inspect/edit | pcbnew bindings | Probe bindings | Prefer IPC, bindings fallback | Probe installed interface |
| Live PCB changes | In-process action plugin only | Same | IPC transactions | Probe installed interface |
| Schematic edit | S-expression files, editor closed | Same | File fallback | Native support requires separate verification |
| ERC | GUI only | Probe CLI `sch erc` | Probe CLI | Probe CLI |
| DRC | pcbnew.WriteDRCReport | Prefer CLI `pcb drc` | Prefer CLI | Probe CLI |
| Gerber/drill/position/PDF/SVG/STEP/netlist | CLI, local help verified | Probe formats | Probe formats | Probe formats |
| IPC-2581 / ODB++ | Not in local CLI | Probe | Probe | Probe |
| Zone fill | pcbnew.ZONE_FILLER | Probe | Prefer supported IPC | Probe |
| DSN export | pcbnew.ExportSpecctraDSN(board,path) | Probe | Probe | Probe |
| SES import | In-process pcbnew.ImportSpecctraSES(path) | Probe | Probe IPC | Probe |
| Simulation | SPICE export; ngspice executable missing | Optional ngspice | Optional ngspice | Optional ngspice |
| GUI / screenshots | X11 or XWayland only when reachable; AT-SPI optional | Session dependent | Session dependent | Session dependent |
| Native Wayland input | Requires accessibility or user-authorized desktop APIs | Same | Same | Same |

Priority: supported native IPC → CLI → installed bindings → structured files →
verified GUI controls. Read-only headless operations do not require a desktop.
Never advertise live mode for an out-of-process pcbnew script: it edits its own
board object, not the user's open editor.

## Sources inspected

- [Official KiCad open-source repository (GitLab)](https://gitlab.com/kicad/code/kicad) and [GitHub source mirror](https://github.com/KiCad/kicad-source-mirror) — inspect directly whenever in doubt about KiCad internals, S-expression schemas, CLI flags, DRC/ERC behavior, or SWIG/IPC bindings across KiCad versions
- [Official kicad-python repository](https://gitlab.com/kicad/code/kicad-python)
- [IPC API and plugin lifecycle](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/)
- [Official Python IPC library](https://docs.kicad.org/kicad-python/)
- [Legacy Python API and action plugins](https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/)
- [KiCad 7 CLI](https://docs.kicad.org/7.0/en/cli/cli.html)
- [Schematic format](https://dev-docs.kicad.org/en/file-formats/sexpr-schematic/)
- [PCB format](https://dev-docs.kicad.org/en/file-formats/sexpr-pcb/)
- [Symbol format](https://dev-docs.kicad.org/en/file-formats/sexpr-symbol-lib/)
- [Footprint format](https://dev-docs.kicad.org/en/file-formats/sexpr-footprint/)
- [Project JSON introduction by KiCad developer](https://forum.kicad.info/t/new-project-file-format/23705)
- [AT-SPI](https://wiki.freedesktop.org/Accessibility/AT-SPI2/)
- [Wayland screenshot portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html)
- [Freerouting CLI](https://github.com/freerouting/freerouting)
- [Agent Skills specification](https://agentskills.io/specification)
- [Codex skill installation paths](https://developers.openai.com/api/reference/cli)

See `implementation-report.md` for final test evidence and remaining limits.
