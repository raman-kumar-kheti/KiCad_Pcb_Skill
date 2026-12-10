from __future__ import annotations
import os
import shutil
import signal
import subprocess
from pathlib import Path
from .errors import EngineeringError, Unsupported


def run(args: list[str], timeout: float = 60, cwd: Path | None = None,
        allowed: tuple[int, ...] = (0,), env: dict | None = None) -> dict:
    """No shell interpolation. Kill the whole child group on timeout."""
    if not args or not shutil.which(args[0]):
        raise Unsupported(f'Executable unavailable: {args[0] if args else "empty command"}')
    p = subprocess.Popen([str(a) for a in args], cwd=cwd, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        raise EngineeringError(f'Command timed out after {timeout}s: {args[0]}')
    result = {'argv': args, 'returncode': p.returncode, 'stdout': out, 'stderr': err}
    if p.returncode not in allowed:
        raise EngineeringError(f'Command failed ({p.returncode}): {args!r}\n{err[-4000:]}\n{out[-4000:]}')
    return result


def cli_help(*parts: str) -> str:
    r = run(['kicad-cli', *parts, '--help'], allowed=(0, 1, 2))
    return r['stdout'] + r['stderr']


def pcbnew_python() -> str:
    """Return a Python interpreter that can import pcbnew."""
    import importlib.util
    import sys
    if importlib.util.find_spec('pcbnew'):
        return sys.executable
    sys_py = '/usr/bin/python3'
    if Path(sys_py).exists():
        return sys_py
    raise Unsupported('pcbnew not importable. Use /usr/bin/python3 or a --system-site-packages venv.')


def pcbnew_module():
    try:
        import pcbnew
    except ImportError as e:
        raise Unsupported('pcbnew not importable. Use /usr/bin/python3 or a --system-site-packages venv.') from e
    return pcbnew
