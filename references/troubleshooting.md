# Troubleshooting

## 1. `pcbnew not importable`
- Cause: `kicadctl` was invoked with a virtualenv/pyenv/conda Python that lacks system site-packages.
- Fix: Run with `/usr/bin/python3 scripts/kicadctl.py ...`. `runtime.pcbnew_python()` also routes `native_worker.py` subprocesses through `/usr/bin/python3` automatically when available.

## 2. `Error: Directory '~/.config/kicad' couldn't be created` or `lib_footprint_issues` in DRC
- Cause: Running inside a read-only sandbox or fresh environment without `~/.config/kicad/<ver>.0/fp-lib-table`.
- Fix: `native_worker.py` automatically detects an absent/unwritable user KiCad config and points `XDG_CONFIG_HOME` / `KICAD_CONFIG_HOME` at a temporary directory seeded with `/usr/share/kicad/template/fp-lib-table`.

## 3. `Installed KiCad has no CLI ERC`
- Cause: KiCad 7.0.x `kicad-cli sch` only provides `export` (CLI `erc`/`drc` arrived in KiCad 8).
- Fix: For DRC, `validation.py` automatically uses `pcbnew.WriteDRCReport` via `native_worker.py`. For ERC on KiCad 7, use `validate erc-gui` (in an X11/XWayland desktop session) or inspect `Schematic Editor -> Inspect -> Electrical Rules Checker` manually.

## 4. `No X11 display` / `X11/XWayland display is not reachable`
- Cause: Headless shell, pure Wayland without XWayland, or sandbox blocking X11 sockets.
- Fix: Headless CLI/file/`pcbnew` operations work without a display. For live GUI `refresh`, `app`, or `screenshot`, run from a session with reachable `DISPLAY` (X11 or XWayland) and `xdotool`/`import`.

## 5. `Operation blocked: KiCad lock file` or `unsaved GUI edits`
- Cause: An editor has the file open or crashed leaving `*.lck` / `~*.lck`.
- Fix: Inspect running KiCad processes (`doctor`) and window titles. Save/close cleanly via `app save-close` or `refresh`, never blindly delete locks.
