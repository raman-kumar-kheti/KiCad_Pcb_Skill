"""Native operations run in a child to contain C++ aborts and enforce timeouts."""
import os
import shutil
import sys
import tempfile
from pathlib import Path
import pcbnew

# Native Python does not initialize KiCad's path variables as the GUI does.
major = pcbnew.GetBuildVersion().split('.')[0]
for kind, dirname in [('FOOTPRINT', 'footprints'), ('SYMBOL', 'symbols'), ('3DMODEL', '3dmodels')]:
    location = Path('/usr/share/kicad') / dirname
    if location.is_dir():
        os.environ.setdefault(f'KICAD{major}_{kind}_DIR', str(location))


def _ensure_kicad_config() -> tempfile.TemporaryDirectory | None:
    cfg_dir = Path(os.environ.get('KICAD_CONFIG_HOME') or (Path.home() / '.config' / 'kicad'))
    fp_table = cfg_dir / f'{major}.0' / 'fp-lib-table'
    if fp_table.is_file() and os.access(cfg_dir, os.W_OK):
        return None
    template = Path('/usr/share/kicad/template/fp-lib-table')
    tmp = tempfile.TemporaryDirectory(prefix='kicad-cfg-')
    target = Path(tmp.name) / 'kicad' / f'{major}.0'
    target.mkdir(parents=True, exist_ok=True)
    if fp_table.is_file():
        shutil.copy2(fp_table, target / 'fp-lib-table')
    elif template.is_file():
        shutil.copy2(template, target / 'fp-lib-table')
    os.environ['XDG_CONFIG_HOME'] = tmp.name
    os.environ['KICAD_CONFIG_HOME'] = str(Path(tmp.name) / 'kicad')
    return tmp


if __name__ == '__main__':
    op, source, target = sys.argv[1:]
    cfg_tmp = _ensure_kicad_config() if op == 'drc' else None
    try:
        board = pcbnew.LoadBoard(source)
        if board is None:
            raise RuntimeError('Board load failed')
        if op == 'drc':
            ok = pcbnew.WriteDRCReport(board, target, pcbnew.EDA_UNITS_MILLIMETRES, True)
        elif op == 'dsn':
            ok = pcbnew.ExportSpecctraDSN(board, target)
        else:
            raise ValueError(op)
        if not ok:
            raise RuntimeError(f'{op} failed')
    finally:
        if cfg_tmp is not None:
            cfg_tmp.cleanup()
