"""Run inside KiCad 7/8's PCB scripting console or an ActionPlugin.

This is a native in-process fallback, NOT IPC. Legacy moves have no native undo
transaction: a pre-edit board snapshot and explicit before coordinates are kept.
"""
from __future__ import annotations
import json
import uuid
from pathlib import Path
from .runtime import pcbnew_module
from .errors import EngineeringError, Unsupported
from .state import boundary, scratch_file


def move(document: str, reference: str, x: float, y: float, report: str) -> dict:
    p = pcbnew_module()
    b = p.GetBoard()
    document = Path(document).resolve()
    if b is None or Path(b.GetFileName()).resolve() != document:
        raise Unsupported('Call in the matching PCB editor scripting process')
    output = boundary(document.parent, report, allow_scratch=True)
    if output.exists():
        raise EngineeringError('Live operation report already exists; inspect it before retrying')
    matches = [f for f in b.GetFootprints() if f.GetReference() == reference]
    if len(matches) != 1 or matches[0].IsLocked():
        raise EngineeringError('Footprint missing, duplicated or locked')
    f = matches[0]
    before = [p.ToMM(f.GetPosition().x), p.ToMM(f.GetPosition().y)]
    backup = scratch_file(document.parent, 'live-backups', str(uuid.uuid4()) + '.kicad_pcb')
    original_name = b.GetFileName()
    if not p.SaveBoard(str(backup), b, True):
        raise EngineeringError('Unable to snapshot active board')
    b.SetFileName(original_name)
    f.SetPosition(p.VECTOR2I(p.FromMM(x), p.FromMM(y)))
    b.SetModified()
    p.Refresh()
    after = [p.ToMM(f.GetPosition().x), p.ToMM(f.GetPosition().y)]
    result = {
        'backend': 'pcbnew-in-process',
        'reference': reference,
        'before': before,
        'after': after,
        'verified': after == [x, y],
        'saved': False,
        'backup': str(backup),
        'native_undo': False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2))
    return result


def import_session(document: str, session: str, report: str) -> dict:
    p = pcbnew_module()
    b = p.GetBoard()
    document = Path(document).resolve()
    if b is None or Path(b.GetFileName()).resolve() != document:
        raise Unsupported('Matching PCB editor process required')
    ses = boundary(document.parent, session, allow_scratch=True)
    output = boundary(document.parent, report, allow_scratch=True)
    if output.exists():
        raise EngineeringError('Import report exists; do not replay session')
    backup = scratch_file(document.parent, 'live-backups', str(uuid.uuid4()) + '.kicad_pcb')
    original = b.GetFileName()
    if not p.SaveBoard(str(backup), b, True):
        raise EngineeringError('Active board backup failed')
    b.SetFileName(original)
    if not p.ImportSpecctraSES(str(ses)):
        raise EngineeringError('Native SES import failed')
    p.Refresh()
    b.SetModified()
    result = {
        'backend': 'pcbnew-in-process',
        'imported': str(ses),
        'backup': str(backup),
        'routing_verified': False,
        'next': 'Save, close, run DRC and netlist parity',
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2))
    return result
