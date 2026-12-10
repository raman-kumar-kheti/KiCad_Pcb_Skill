from __future__ import annotations
import time
from pathlib import Path
from .application import save_close, launch, find_windows
from .errors import EngineeringError, Unsupported
from .gui import X11, desktop_lock
from .recovery import checkpoint
from .screenshot import capture
from .state import digest, assert_closed, boundary


def _infer_editor(document: Path, editor: str | None) -> str:
    if editor:
        return editor
    mapping = {'.kicad_pcb': 'pcb', '.kicad_sch': 'schematic', '.kicad_pro': 'manager'}
    if document.suffix not in mapping:
        raise EngineeringError(f'Cannot infer KiCad editor from suffix: {document.suffix}')
    return mapping[document.suffix]


def edit_and_reopen(document: Path, window: str, editor: str, edit, root: Path) -> dict:
    """Explicit GUI save/close, checkpoint, edit, reopen. Edit is a trusted callable."""
    before = digest(document)
    save_close(window, document)
    assert_closed(document)
    cp = checkpoint(root)
    try:
        result = edit()
    finally:
        opened = launch(document, editor, root)
    return {
        'before_sha256': before,
        'after_sha256': digest(document),
        'checkpoint': cp['id'],
        'edit_result': result,
        'application': opened,
        'viewport_restored': False,
        'next': 'Inspect reopened document; use Home/Zoom to Fit after verifying editor shortcut.',
    }


def refresh_editor(
    document: Path,
    root: Path,
    editor: str | None = None,
    mode: str = 'auto',
    zoom_fit: bool = True,
    screenshot: Path | None = None,
) -> dict:
    """Hybrid KiCad live synchronization.

    Priority:
    1. KiCad 9+ native IPC (when reachable for PCB).
    2. X11/XWayland GUI safe save/close + reload (or launch if not yet open),
       optional Zoom-to-Fit ('Home'), and optional window screenshot.
    """
    document = boundary(root, document)
    if not document.exists():
        raise EngineeringError(f'Document does not exist: {document}')
    target_editor = _infer_editor(document, editor)

    # 1. Try native IPC for KiCad 9+ PCB editor when requested/auto.
    if mode in {'auto', 'ipc'} and target_editor == 'pcb':
        try:
            from .ipc import IPC
            api = IPC()
            api.ensure_document(document)
            result = {
                'backend': 'ipc',
                'refreshed': True,
                'editor': target_editor,
                'document': str(document),
                'document_sha256': digest(document),
                'reopened': False,
            }
            if screenshot is not None:
                shot = boundary(root, screenshot)
                wins = find_windows(document)
                if len(wins) == 1:
                    result['screenshots'] = [capture(shot, wins[0]['id'], root.name, target_editor, description='IPC refresh view', project_root=root)['path']]
            return result
        except Unsupported:
            if mode == 'ipc':
                raise

    # 2. X11 / XWayland hybrid GUI reload or launch.
    if mode not in {'auto', 'reopen', 'gui'}:
        raise EngineeringError(f'Unsupported refresh mode: {mode}')

    with desktop_lock():
        gui = X11()
        existing = find_windows(document)
        reopened = False
        if len(existing) > 1:
            raise EngineeringError('Multiple matching KiCad windows open; pass explicit window or close extras')
        if existing:
            win = existing[0]
            if win['title'].lstrip().startswith('*'):
                raise EngineeringError(
                    f'KiCad window {win["id"]} ({win["title"]}) has unsaved GUI edits; '
                    'save or resolve them before refreshing from disk'
                )
            save_close(win['id'], document)
            assert_closed(document)
            opened = launch(document, target_editor, root)
            reopened = True
        else:
            opened = launch(document, target_editor, root)

        wins = opened.get('windows') or ([opened['window']] if 'window' in opened else find_windows(document))
        win_id = wins[0]['id'] if wins else None
        if win_id and zoom_fit and target_editor in {'pcb', 'schematic'}:
            gui.activate(win_id)
            gui.key(win_id, 'Home')
            time.sleep(0.25)

        shots = []
        if screenshot is not None:
            if not win_id:
                raise EngineeringError('Cannot capture screenshot: no KiCad window handle available')
            shot_path = boundary(root, screenshot, allow_scratch=True)
            meta = capture(shot_path, win_id, root.name, target_editor, description='Refreshed KiCad view', project_root=root)
            shots.append(meta['path'])

        return {
            'backend': 'gui-reload' if reopened else 'gui-launch',
            'refreshed': True,
            'reopened': reopened,
            'editor': target_editor,
            'document': str(document),
            'document_sha256': digest(document),
            'window': wins[0] if wins else None,
            'zoom_fit': bool(win_id and zoom_fit and target_editor in {'pcb', 'schematic'}),
            'screenshots': shots,
        }
