"""KiCad 7 English GTK ERC workflow. Uses live controls and clean modal recovery."""
from __future__ import annotations
import json
import time
import uuid
from pathlib import Path
from .application import launch, belongs
from .gui import X11, Accessibility, desktop_lock
from .screenshot import capture
from .state import digest, boundary, scratch_file
from .validation import parse_erc
from .errors import EngineeringError


def _dismiss_modal(g: X11, pid: int, title: str) -> None:
    for w in g.windows():
        if w['pid'] == pid and w['title'] == title:
            try:
                g.key(w['id'], 'Escape')
                time.sleep(0.15)
            except Exception:
                pass


def erc(document: Path, output: Path | None, root: Path) -> dict:
    document = boundary(root, document)
    if output is None:
        output = scratch_file(root, 'erc', f'{document.stem}-{uuid.uuid4().hex[:8]}.rpt')
    else:
        output = boundary(root, output, allow_scratch=True)
    if output.exists():
        raise EngineeringError('ERC output already exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    with desktop_lock():
        launch(document, 'schematic', root)
        g = X11()
        api = Accessibility()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            frames = [w for w in g.windows() if belongs(w, document)]
            if len(frames) == 1:
                break
            time.sleep(.2)
        else:
            raise EngineeringError('Schematic editor not ready')
        frame = frames[0]
        try:
            api.named_action(frame['title'], 'Electrical Rules Checker')
            api.named_action('Electrical Rules Checker', 'Run ERC')
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                nodes = api.nodes()
                run_nodes = [n for _, n in nodes if n.get_name() == 'Run ERC']
                if len(run_nodes) == 1 and run_nodes[0].get_state_set().contains(api.api.StateType.ENABLED):
                    break
                time.sleep(.2)
            else:
                raise EngineeringError('ERC did not finish before timeout')
            erc_window = next(w for w in g.windows() if w['pid'] == frame['pid'] and w['title'] == 'Electrical Rules Checker')
            erc_png = scratch_file(root, 'erc', f'{output.stem}.png')
            capture(erc_png, erc_window['id'], root.name, 'erc', description='Actual KiCad ERC results', project_root=root)
            api.named_action('Electrical Rules Checker', 'Save…')
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                dialogs = [w for w in g.windows() if w['pid'] == frame['pid'] and w['title'] == 'Save Report to File']
                if len(dialogs) == 1:
                    break
                time.sleep(.2)
            else:
                raise EngineeringError('Expected GTK report-save dialog unavailable')
            dialog = dialogs[0]
            g.activate(dialog['id'])
            g.key(dialog['id'], 'ctrl+l')
            time.sleep(0.25)
            g.key(dialog['id'], 'ctrl+a')
            g.key(dialog['id'], 'BackSpace')
            g.type(dialog['id'], str(output))
            time.sleep(0.15)
            # Prefer explicit GTK Save button action via AT-SPI, then Return/Alt+s fallback.
            try:
                api.named_action('Save Report to File', 'Save')
            except Exception:
                g.key(dialog['id'], 'Return')
                time.sleep(0.3)
                if not output.exists():
                    g.key(dialog['id'], 'alt+s')
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not output.exists():
                time.sleep(.2)
            if not output.exists():
                raise EngineeringError('ERC report was not saved; dialog dismissed safely without leaving KiCad blocked')
            parsed = parse_erc(output.read_text())
            parsed.update(
                backend='gui-erc',
                report=str(output),
                document=str(document),
                document_sha256=digest(document),
                screenshots=[str(erc_png)],
            )
            scratch_file(root, 'erc', f'{output.stem}.json').write_text(json.dumps(parsed, indent=2))
            return parsed
        finally:
            _dismiss_modal(g, frame['pid'], 'Save Report to File')
            try:
                api.named_action('Electrical Rules Checker', 'Close')
            except Exception:
                _dismiss_modal(g, frame['pid'], 'Electrical Rules Checker')
