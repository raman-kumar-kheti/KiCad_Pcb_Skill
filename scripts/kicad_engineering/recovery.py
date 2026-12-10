from __future__ import annotations
import json
import shutil
import uuid
from pathlib import Path
from .state import agent_root, boundary, digest, assert_closed, stamp, atomic_write
from .errors import EngineeringError


def checkpoint(root: Path) -> dict:
    root = root.resolve()
    ident = str(uuid.uuid4())
    dest = agent_root(root) / 'checkpoints' / ident
    files = {}
    for p in root.rglob('*'):
        rel = p.relative_to(root)
        if '.kicad-agent' in rel.parts or '.git' in rel.parts or p.is_dir():
            continue
        if p.is_symlink():
            raise EngineeringError(f'Checkpoint refuses symlink: {p}')
        assert_closed(p)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        files[str(rel)] = digest(p)
    dest.mkdir(parents=True, exist_ok=True)
    manifest = {'id':ident, 'created':stamp(), 'path':str(dest), 'files':files}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    return manifest


def restore(root: Path, ident: str, approved: bool = False) -> dict:
    if not approved:
        raise EngineeringError('Restore overwrites current files; use --approve-destructive after user authorization')
    dest = boundary(agent_root(root) / 'checkpoints', ident)
    manifest = json.loads((dest / 'manifest.json').read_text())
    # Preflight all members before touching any current file.
    for rel, sha in manifest['files'].items():
        src, target = boundary(dest, rel), boundary(root, rel)
        if digest(src) != sha:
            raise EngineeringError(f'Corrupt checkpoint member: {rel}')
        assert_closed(target)
    before = checkpoint(root)
    for rel in manifest['files']:
        target = boundary(root, rel)
        atomic_write(target, boundary(dest, rel).read_bytes(), digest(target), project_root=root)
    return {'restored':ident, 'previous_checkpoint':before['id'],
            'warning':'Files created after checkpoint are preserved; restore is not a deletion operation.'}
