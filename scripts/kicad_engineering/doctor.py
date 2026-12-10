from __future__ import annotations
import importlib.util
import os
import platform
import shutil
import sys
from pathlib import Path
from .runtime import run, cli_help


def processes() -> list[dict]:
    found = []
    for p in Path('/proc').glob('[0-9]*'):
        try:
            name = (p / 'comm').read_text().strip()
            if name in {'kicad','pcbnew','eeschema','gerbview','_pcbnew','_eeschema'}:
                args = (p / 'cmdline').read_bytes().decode(errors='replace').split('\0')
                found.append({'pid': int(p.name), 'name': name, 'args': args})
        except (OSError, ValueError):
            continue
    return found


def diagnose() -> dict:
    names = ['kicad','kicad-cli','pcbnew','eeschema','gerbview','bitmap2component','python3','xdotool','wmctrl',
             'xwininfo','import','gdbus','ngspice','java','freerouting','bwrap']
    executables = {n: shutil.which(n) for n in names}
    modules = {}
    for n in ['pcbnew','kipy','PIL','pyatspi','gi']:
        spec = importlib.util.find_spec(n)
        modules[n] = spec.origin if spec else None
    version = run(['kicad-cli','version'])['stdout'].strip() if executables['kicad-cli'] else None
    helptexts = {k: cli_help(k) for k in ['pcb','sch']} if version else {}
    display = False
    if executables['xdotool'] and os.getenv('DISPLAY'):
        display = run(['xdotool','getdisplaygeometry'], allowed=(0,1))['returncode'] == 0
    socket_roots = [Path('/tmp/kicad'), Path(os.getenv('XDG_RUNTIME_DIR','/tmp')) / 'kicad']
    sockets = [str(p) for d in socket_roots if d.exists() for p in d.glob('**/*') if p.is_socket()]
    if os.getenv('KICAD_API_SOCKET'):
        sockets.append(os.environ['KICAD_API_SOCKET'])
    libraries = {kind: str(Path('/usr/share/kicad') / kind) for kind in ['symbols','footprints']
                 if (Path('/usr/share/kicad') / kind).is_dir()}
    major = int(version.split('.')[0]) if version and version[0].isdigit() else 0
    ipc_live = False
    if major >= 9 and modules['kipy'] and sockets:
        try:
            from .ipc import IPC
            IPC(sockets[0], timeout_ms=500)
            ipc_live = True
        except Exception:
            ipc_live = False
    return {'os':platform.platform(), 'python':sys.version, 'python_executable':sys.executable,
            'kicad_version':version, 'executables':executables, 'modules':modules,
            'processes':processes(), 'ipc_sockets':sockets, 'libraries':libraries,
            'session':{'type':os.getenv('XDG_SESSION_TYPE'), 'display':os.getenv('DISPLAY'),
                       'wayland':os.getenv('WAYLAND_DISPLAY'), 'x11_reachable':display},
            'capabilities':{'ipc_candidate':major >= 9 and bool(modules['kipy']),
                            'ipc_live_verified':ipc_live, 'pcb_bindings':bool(modules['pcbnew']),
                            'cli_erc':'erc' in helptexts.get('sch','').split(),
                            'cli_drc':'drc' in helptexts.get('pcb','').split(),
                            'schematic_files':True, 'x11_gui':display,
                            'window_screenshot':display and bool(executables['import']),
                            'ngspice':bool(executables['ngspice'])},
            'missing_optional':[n for n in ['ngspice','freerouting','wmctrl'] if not executables[n]]}
