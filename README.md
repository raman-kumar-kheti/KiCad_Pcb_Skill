# KiCad engineering Agent Skill

A portable local skill and Python toolset for existing agents, designed to adapt
across KiCad versions (7, 8, 9, 10+) via runtime capability probing (`doctor`,
`kicad-cli --help`, `pcbnew`, and `kicad-python` IPC). No standalone UI, LLM
integration, MCP server, or cloud service is required.

On this test machine it was verified against **KiCad 7.0.11 on Ubuntu**, and
includes an inspected `kicad-python 0.3.0` IPC adapter for KiCad 9+ plus
open-source KiCad reference guidance. See the
[implementation report](references/implementation-report.md) for verified host
details and version-probed capabilities.

## Start

```bash
bash scripts/setup.sh
/usr/bin/python3 scripts/kicadctl.py --project /absolute/project/root doctor
/usr/bin/python3 scripts/kicadctl.py --project /absolute/project/root project create --name demo
/usr/bin/python3 scripts/kicadctl.py --project /absolute/project/root checkpoint
```

`pcbnew` comes from the system KiCad distribution via `/usr/bin/python3`. For
optional KiCad 9+ IPC (`kicad-python==0.3.0`), run `bash scripts/setup.sh --ipc`
to install it into `${XDG_DATA_HOME:-$HOME/.local/share}/kicad-engineering/venv`
without invoking `sudo`.

## Install for an agent

Keep the whole folder together, including scripts, references, and assets.

```bash
# Codex, repository-local:
python3 scripts/install_skill.py /your/repository/.agents/skills/kicad-engineering
# Claude Code, repository-local:
python3 scripts/install_skill.py /your/repository/.claude/skills/kicad-engineering
```

Start a new agent session after installation. Example request:

> Use $kicad-engineering to inspect this board, explain the ERC/DRC findings,
> correct the verified issues, show the changes in KiCad, and export a draft
> fabrication package.

For Google Antigravity or another Agent Skills-compatible host, put this folder
in that host's documented skill discovery directory, or explicitly ask it to read
the absolute `SKILL.md` path and run the scripts. Host-specific discovery has not
been tested for those products. The toolset itself needs terminal/filesystem access.

The folder metadata follows the [Agent Skills specification](https://agentskills.io/specification).
Codex and Claude paths are documented in [OpenAI's installation guidance](https://developers.openai.com/api/reference/cli).

## Examples and tests

### Example PCB Output

2D routed layout and 3D viewer output from a KiCad board designed with the skill:

![KiCad 2D PCB Layout](examples/screenshots/pcb-layout-2d.png)

![KiCad 3D Viewer](examples/screenshots/pcb-3d-view.png)

- `examples/simple-led-circuit`: three components, manually programmed routing.
- `examples/voltage-regulator`: LM1117MP-3.3, native Freerouting session import.
- `examples/esp32-development-board`: externally powered UART development carrier,
  module land-pattern derivative, antenna keepout, native routing import.

Each example contains real KiCad files, reports, and manufacturing artifacts.
Rebuild initial designs into **new directories** with `scripts/build_examples.py`.
The regulator and ESP32 generator deliberately emits a placement/routing input;
their delivered routed boards additionally went through Freerouting and native
GUI import. Commands to reproduce that stage are in [routing.md](references/routing.md).

```bash
/usr/bin/python3 scripts/test_all.py
/usr/bin/python3 scripts/build_examples.py led /tmp/new-led-example
```

Tests distinguish actual KiCad integration from pure Python checks and optional
dependencies. Desktop control is never silently exercised by the standard test
runner.

## Contributing

Contributions, KiCad version compatibility fixes, new examples, and bug reports are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for setup instructions, test commands, and pull request guidelines.

## License

This project is licensed under the [MIT License](LICENSE).

Example KiCad library assets retain their original upstream licenses where noted (for example, [KICAD-LIBRARY-LICENSE.txt](examples/esp32-development-board/KICAD-LIBRARY-LICENSE.txt) under CC-BY-SA-4.0 with exception).
