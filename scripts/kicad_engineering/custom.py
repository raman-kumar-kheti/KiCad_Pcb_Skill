from __future__ import annotations
import os
import sys
from pathlib import Path
from .state import boundary
from .runtime import run
from .errors import EngineeringError


def execute(root: Path,script: Path,timeout: float=60) -> dict:
    script=boundary(root,script)
    if script.suffix!='.py' or not script.is_file():raise EngineeringError('Custom script must be a .py file inside the project')
    # A real OS write/network boundary, not a claim that Python itself is sandboxed.
    env=dict(os.environ);env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]);env['KICAD_PROJECT_ROOT']=str(root.resolve())
    args=['bwrap','--die-with-parent','--new-session','--unshare-net','--ro-bind','/','/',
          '--bind',str(root.resolve()),str(root.resolve()),'--tmpfs','/tmp','--proc','/proc','--dev','/dev',
          '--chdir',str(root.resolve()),'--',sys.executable,str(script)]
    return {'backend':'bubblewrap','command':run(args,timeout=timeout,env=env),
            'warning':'Scripts have project write access and filesystem read access. They remain subject to the host agent permissions.'}
