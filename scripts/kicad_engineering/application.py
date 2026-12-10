from __future__ import annotations
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from .gui import X11
from .errors import EngineeringError,Unsupported
from .state import stamp,agent_root

EDITORS={'manager':'kicad','schematic':'eeschema','pcb':'pcbnew','gerber':'gerbview'}


def belongs(window: dict,document: Path) -> bool:
    title=window['title'].lstrip('* ').split(' — ',1)[0]
    if title not in {document.stem,document.name,f'{document.stem} — KiCad'}:return False
    try:
        args=Path(f'/proc/{window["pid"]}/cmdline').read_bytes().decode(errors='replace').split('\0')
        targets={str(document.resolve()),str(document.with_suffix('.kicad_pro').resolve())}
        return any(t in args for t in targets)
    except (OSError,UnicodeError):return False


def find_windows(document: Path) -> list[dict]:
    gui=X11()
    return [w for w in gui.windows() if belongs(w,document)]


def launch(document: Path,editor: str,root: Path,timeout: float=20) -> dict:
    if editor not in EDITORS:raise Unsupported('Launch manager/schematic/pcb/gerber. Symbol/footprint/3D editors are opened from verified GUI menus.')
    if not document.exists():raise EngineeringError('Document does not exist')
    gui=X11()
    # Reuse only an unambiguous title match. Do not create a second edit session.
    existing=[w for w in gui.windows() if belongs(w,document)]
    if len(existing)>1:raise EngineeringError('Multiple matching windows; select one explicitly')
    if existing:gui.activate(existing[0]['id']);return {'reused':True,'window':existing[0]}
    binary=shutil.which(EDITORS[editor])
    if not binary:raise Unsupported(f'{editor} executable missing')
    artifacts=agent_root(root);artifacts.mkdir(parents=True,exist_ok=True)
    log=(artifacts/(editor+'.log')).open('a')
    process=subprocess.Popen([binary,str(document.resolve())],stdout=log,stderr=log,start_new_session=True)
    log.close()
    state={'pid':process.pid,'editor':editor,'document':str(document.resolve()),'launched':stamp()}
    (artifacts/'application.json').write_text(json.dumps(state,indent=2))
    deadline=time.monotonic()+timeout
    last_windows=[]
    while time.monotonic()<deadline:
        if process.poll() is not None:raise EngineeringError(f'KiCad exited with {process.returncode}; inspect {artifacts/(editor+".log")}')
        windows=[w for w in gui.windows() if w['pid']==process.pid or document.name in w['title'] or document.stem in w['title']]
        if windows:
            last_windows=windows
            if any(belongs(w,document) for w in windows):
                time.sleep(0.35)
                windows=[w for w in gui.windows() if belongs(w,document)] or windows
                state['windows']=windows;state['ready_document_verified']=True;state['warning']=None
                return state
        time.sleep(0.2)
    if last_windows:
        state['windows']=last_windows;state['ready_document_verified']=False
        state['warning']='Inspect dialogs and title before engineering actions'
        return state
    raise EngineeringError('No KiCad window became visible before timeout; process is recorded for recovery')


def save_close(window: str,document: Path,timeout: float=10) -> dict:
    gui=X11();info=gui.inspect(window)
    if not belongs(info,document):raise EngineeringError('Window title/process does not match document')
    gui.key(window,'ctrl+s')
    time.sleep(0.25)
    after=gui.inspect(window)
    if after['title'].startswith('*'):raise EngineeringError('Document still marked unsaved; inspect save dialog')
    from .gui import Accessibility
    try:Accessibility().named_action(after['title'],'Quit')
    except Unsupported:gui.key(window,'ctrl+q')
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if not any(w['id']==info['id'] for w in gui.windows()):
            from .state import assert_closed
            assert_closed(document)
            return {'closed':info['id'],'document':str(document)}
        time.sleep(0.2)
    raise EngineeringError('Editor did not close; inspect pending dialog. No forced termination was attempted.')
