# Contributing to KiCad engineering Agent Skill

Contributions, bug reports, KiCad version compatibility fixes (KiCad 7, 8, 9, 10+), new examples, and documentation improvements are welcome!

## Getting started

1. Fork the repository on GitHub and clone your fork:
   ```bash
   git clone https://github.com/<your-username>/KiCad_Pcb_Skill.git
   cd KiCad_Pcb_Skill
   ```
2. Check your local environment and run setup if needed:
   ```bash
   bash scripts/setup.sh
   /usr/bin/python3 scripts/kicadctl.py --project /tmp/kicad-doctor-check doctor
   ```
   For optional KiCad 9+ IPC support (`kicad-python==0.3.0`), run:
   ```bash
   bash scripts/setup.sh --ipc
   ```
3. Run the test suite:
   ```bash
   /usr/bin/python3 scripts/test_all.py
   ```
   Note: `/usr/bin/python3` is used so system `pcbnew` bindings from KiCad are available. Keep `.venv/` outside the repository root (the unit tests enforce that no `.venv` directory lives inside the skill folder).

## Contribution guidelines

- **Version-aware & portable**: Prefer runtime capability probing (`doctor`, `kicad-cli --help`, `inspect.signature`) over hardcoded KiCad version assumptions or host-specific paths.
- **Safety & verification integrity**: Never bypass KiCad lock/open-editor guards, fake ERC/DRC/parity passes, or silence validation errors.
- **No personal paths or generated bloat**: Do not commit `.venv/`, `.kicad-agent/`, `test-artifacts/`, `__pycache__/`, `*.kicad_prl`, or local `/home/...` or `/Users/...` paths.
- **Tests & docs**: Add or update tests under `tests/unit/`, `tests/integration/`, or `tests/end-to-end/` when changing behavior, and update `references/` or `README.md` if commands or capabilities change.

## Submitting a Pull Request

1. Create a feature branch from `master`:
   ```bash
   git checkout -b feat/your-change
   ```
2. Make focused, well-tested commits.
3. Run `/usr/bin/python3 scripts/test_all.py` and note your KiCad version, OS, and test results in the PR description.
4. Open a Pull Request against `master`.

## Reporting issues

When opening a bug report, please include:
- Your OS and KiCad version (`kicad-cli --version`)
- Output from `doctor` (with any personal paths redacted)
- Display environment (X11, Wayland, or headless)
- Minimal steps to reproduce

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
