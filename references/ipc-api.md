# IPC and live modification

The host has KiCad 7, which has no native IPC. Installing a client library cannot
add an IPC server to it. The bundled adapter was checked against the installed
official **kicad-python 0.3.0** source and real Python signatures, not a guessed API.

```python
from pathlib import Path
from kicad_engineering.ipc import IPC
api = IPC()  # honors KICAD_API_SOCKET/token through official client defaults
print(api.capabilities())
api.move(Path('/project/demo.kicad_pcb'), 'R1', 65, 55, save=True)
```

The adapter checks the active board filename, unique reference, locked state,
update response, and post-commit position. It uses `begin_commit`, `push_commit`
and `drop_commit`; a server-side failure is not replayed automatically. A future
client/server mismatch must be investigated, not hidden by changing files behind
the editor. General API work can use `api.transaction(...)` and the real board.

The relevant 0.3.0 geometry constructor is `Vector2.from_xy_mm`, not `from_mm`.
Footprints returned by `get_footprints()` are `FootprintInstance` objects;
references are `reference_field.text.value`. Document identity is
`board.document.board_filename`.

KiCad 7/8 can display native changes through `legacy_live.py` running in KiCad's
Python process. `app legacy-move` targets the verified KiPython shell control,
backs up the active board, modifies it, redraws, reads it back, and captures
before/after images. No native undo is claimed for this fallback. File-based
edits instead require save/close/reopen.

Current developer docs discuss schematic and headless support in KiCad 11. This
package does not claim those newer interfaces are tested or covered by its
pinned 0.3.0 adapter. See [official IPC guidance](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/)
and [official Python API](https://docs.kicad.org/kicad-python/).
