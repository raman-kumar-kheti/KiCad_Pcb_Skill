from __future__ import annotations
import copy
import os
from pathlib import Path
from . import sexpr as s
from .state import atomic_write, digest, boundary
from .errors import EngineeringError


def roots(kind: str, project: Path | None = None) -> list[Path]:
    paths = []
    for key, val in os.environ.items():
        if key.startswith('KICAD') and key.endswith('_' + ('SYMBOL_DIR' if kind == 'symbol' else 'FOOTPRINT_DIR')):
            paths.append(Path(val))
    sub = 'symbols' if kind == 'symbol' else 'footprints'
    for base in [Path('/usr/share/kicad'), Path('/usr/local/share/kicad'), Path('/app/share/kicad')]:
        paths.append(base / sub)
    if project:
        paths.insert(0, project)
    return list(dict.fromkeys(p for p in paths if p.is_dir()))


def library_path(lib: str, kind: str, project: Path | None = None) -> Path:
    if project:
        table = project / ('sym-lib-table' if kind == 'symbol' else 'fp-lib-table')
        if table.exists():
            for entry in s.children(s.load(table), 'lib'):
                if s.value(entry, 'name') == lib:
                    uri = str(s.value(entry, 'uri')).replace('${KIPRJMOD}', str(project.resolve()))
                    return Path(os.path.expandvars(uri))
    suffix = '.kicad_sym' if kind == 'symbol' else '.pretty'
    for root in roots(kind, project):
        p = root / (lib + suffix)
        if p.exists():
            return p
    raise EngineeringError(f'Library not found: {lib} ({kind})')


def get_symbol(lib_id: str, project: Path | None = None) -> list:
    lib, name = lib_id.split(':', 1)
    tree = s.load(library_path(lib, 'symbol', project))
    syms = {x[1]: x for x in s.children(tree, 'symbol')}
    def resolve(n: str, seen: set[str]) -> list:
        if n in seen or n not in syms:
            raise EngineeringError(f'Invalid symbol inheritance: {n}')
        obj = copy.deepcopy(syms[n])
        base = s.value(obj, 'extends')
        if base:
            parent = resolve(str(base), seen | {n})
            own_props = {x[1] for x in s.children(obj, 'property')}
            inherited = [x for x in parent[2:] if not (isinstance(x, list) and x[0] == 'property' and x[1] in own_props)]
            obj = [s.Atom('symbol'), n, *inherited, *[x for x in obj[2:] if not (isinstance(x,list) and x[0]=='extends')]]
            for part in s.children(obj, 'symbol'):
                part[1] = n + '_' + str(part[1]).rsplit('_',2)[-2] + '_' + str(part[1]).rsplit('_',1)[-1]
        return obj
    return resolve(name, set())


def search(query: str, kind: str = 'symbol', project: Path | None = None, limit: int = 100) -> list[dict]:
    result = []
    for root in roots(kind, project):
        if kind == 'symbol':
            for p in sorted(root.glob('*.kicad_sym')):
                for obj in s.children(s.load(p), 'symbol'):
                    props = {x[1]:x[2] for x in s.children(obj, 'property')}
                    if query.casefold() in (str(obj[1]) + ' ' + str(props)).casefold():
                        result.append({'id':p.stem + ':' + obj[1], 'path':str(p), 'properties':props})
                        if len(result) >= limit:
                            return result
        else:
            for p in sorted(root.glob('*.pretty/*.kicad_mod')):
                if query.casefold() in p.stem.casefold():
                    result.append({'id':p.parent.stem + ':' + p.stem, 'path':str(p)})
                    if len(result) >= limit:
                        return result
    return result


def register(project: Path, name: str, library: Path, kind: str) -> Path:
    library = boundary(project, library)
    if not library.exists():
        raise EngineeringError(f'Library does not exist: {library}')
    tag = 'sym_lib_table' if kind == 'symbol' else 'fp_lib_table'
    path = project / ('sym-lib-table' if kind == 'symbol' else 'fp-lib-table')
    tree = s.load(path) if path.exists() else s.node(tag)
    uri = '${KIPRJMOD}/' + str(library.relative_to(project.resolve()))
    existing = next((x for x in s.children(tree, 'lib') if s.value(x,'name') == name), None)
    if existing:
        if s.value(existing,'uri') != uri:
            raise EngineeringError(f'Library nickname already registered: {name}')
        return path
    tree.append(s.node('lib',s.node('name',name),s.node('type','KiCad'),s.node('uri',uri),s.node('options',''),s.node('descr','')))
    atomic_write(path,(s.dumps(tree)+'\n').encode(),digest(path),s.load)
    return path
