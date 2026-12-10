"""Verified GUI bridge to the official in-process pcbnew API on KiCad 7/8."""
from __future__ import annotations
import json
import time
import uuid
from pathlib import Path
from .application import launch, belongs
from .gui import X11, Accessibility, desktop_lock
from .screenshot import capture
from .state import boundary, agent_root
from .errors import EngineeringError
from .runtime import run


def execute(document: Path, action: str, arguments: dict, root: Path) -> dict:
    with desktop_lock():
        return _execute(document, action, arguments, root)


def _execute(document: Path, action: str, arguments: dict, root: Path) -> dict:
    if action not in {'move', 'import_session'}:
        raise EngineeringError('Legacy GUI bridge permits move or import_session')
    document = boundary(root, document)
    launch(document, 'pcb', root)
    g = X11()
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        windows = [w for w in g.windows() if belongs(w, document)]
        if len(windows) == 1:
            break
        time.sleep(.2)
    else:
        raise EngineeringError('Matching PCB editor did not become ready')
    board_window = windows[0]
    ident = str(uuid.uuid4())
    scratch = agent_root(root) / 'live' / ident
    scratch.mkdir(parents=True, exist_ok=True)
    g.activate(board_window['id'])
    before_shot = scratch / 'before.png'
    capture(before_shot, board_window['id'], root.name, 'pcb', ident, action + ' before', project_root=root)
    api = Accessibility()
    if not any(w['pid'] == board_window['pid'] and w['title'] == 'KiPython' for w in g.windows()):
        api.named_action(board_window['title'], 'Scripting Console')
    deadline = time.monotonic() + 10
    console = None
    while time.monotonic() < deadline:
        matches = [w for w in g.windows() if w['pid'] == board_window['pid'] and w['title'] == 'KiPython']
        if len(matches) == 1:
            console = matches[0]
            break
        time.sleep(.1)
    if console is None:
        raise EngineeringError('KiPython console not visible; inspect current GUI state before retry')
    # wx's console retains focus in its Namespace pane. Locate its actual shell
    # scroll pane from AT-SPI, then derive the click from current widget geometry.
    g.activate(console['id'])
    nodes = api.nodes()
    frames = [p for p, n in nodes if n.get_name() == 'KiPython' and n.get_process_id() == console['pid']]
    shells = [p for p, n in nodes if n.get_name() == '*Shell*' and any(p[:len(f)] == f for f in frames)]
    panes = [n for p, n in nodes if n.get_role_name() == 'scroll pane' and any(p[:len(f)] == f for f in shells)]
    if not panes:
        raise EngineeringError('Cannot identify KiPython shell input')
    capture(scratch / 'console-before.png', console['id'], project_root=root)
    rect = panes[0].get_component_iface().get_extents(api.api.CoordType.SCREEN)
    geo = g.inspect(console['id'])['geometry']
    g.click(console['id'], rect.x - geo['x'] + rect.width // 2, rect.y - geo['y'] + rect.height // 2)
    run(['xdotool', 'key', '--clearmodifiers', 'ctrl+End'])
    report = scratch / 'result.json'
    kwargs = dict(arguments, document=str(document), report=str(report))
    if 'session' in kwargs:
        kwargs['session'] = str(boundary(root, kwargs['session'], allow_scratch=True))
    module_dir = str(Path(__file__).resolve().parents[1])
    code = f'import sys; sys.path.insert(0, {module_dir!r}); import kicad_engineering.legacy_live as agent_live; agent_live.{action}(**{kwargs!r})'
    if g.active()['id'] != console['id']:
        raise EngineeringError('Console lost focus before typing')
    run(['xdotool', 'type', '--clearmodifiers', '--delay', '1', '--', code])
    if g.active()['id'] != console['id']:
        raise EngineeringError('Console lost focus; command was not submitted')
    run(['xdotool', 'key', '--clearmodifiers', 'Return'])
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not report.exists():
        time.sleep(.2)
    if not report.exists():
        capture(scratch / 'console-error.png', console['id'], project_root=root)
        raise EngineeringError(f'No live operation report. Inspect {scratch / "console-error.png"}; do not replay blindly')
    data = json.loads(report.read_text())
    current = g.inspect(board_window['id'])
    api.named_action(current['title'], 'Scripting Console')
    g.activate(board_window['id'])
    time.sleep(.4)
    after_shot = scratch / 'after.png'
    capture(after_shot, board_window['id'], root.name, 'pcb', ident, action + ' after', project_root=root)
    data['screenshots'] = [str(before_shot), str(after_shot)]
    data['report'] = str(report)
    return data
