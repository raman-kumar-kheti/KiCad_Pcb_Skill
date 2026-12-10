# GUI automation and live KiCad synchronization

## Hybrid synchronization strategy (`kicadctl refresh`)
1. **KiCad 9+ Native IPC** (`ipc.py`): When `kicad-python==0.3.0` and a KiCad 9+ IPC socket are active, PCB edits commit atomically via `begin_commit`/`push_commit` and refresh live in the editor.
2. **KiCad 7/8 Live In-Process Bridge** (`live_gui.py` + `legacy_live.py`): For live PCB `move` and `import_session`, drives KiCad's `KiPython` Scripting Console via AT-SPI + `xdotool` on X11/XWayland, snapshots `.kicad-agent/live-backups/`, modifies the live board, calls `pcbnew.Refresh()`, and captures before/after screenshots.
3. **Hybrid Safe Save/Close/Reload** (`refresh.py` `refresh_editor` / `edit_and_reopen`): Works for **both schematics and PCBs** on KiCad 7/8/9. If a KiCad window is already open with no unsaved `*` marker, saves/closes cleanly, reloads the updated file in KiCad, optionally triggers `Home` (Zoom to Fit), and captures an updated screenshot. If KiCad is not yet open, launches it directly on the document.

## Ubuntu X11 & Wayland rules
- On pure Wayland without XWayland (`DISPLAY` unset or unreachable), `xdotool` and ImageMagick `import` cannot inspect or capture windows (`doctor.py` reports `x11_gui: false`).
- On Ubuntu GNOME Wayland with XWayland (`DISPLAY=:0`), X11 window discovery/activation/capture works only when the process can reach the user's XWayland socket (not inside an isolated terminal sandbox without X11 access).
- Prefer AT-SPI (`Accessibility.named_action`) over fixed screen coordinates. Coordinate clicks (`gui click`) strictly require a fresh screenshot (`< 120s` old) and bounds validation.
- Serialize all GUI calls with `desktop_lock()` so concurrent agents never steal focus.
