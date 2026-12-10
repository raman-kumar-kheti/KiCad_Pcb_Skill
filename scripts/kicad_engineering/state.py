from __future__ import annotations
import fcntl
import hashlib
import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator
from .errors import Conflict, EngineeringError
from .doctor import processes


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def scratch_base() -> Path:
    """Conversation/agent-level temp root for internal files not meant to clutter user projects."""
    env_dir = os.getenv('KICAD_AGENT_SCRATCH_DIR') or os.getenv('AGENT_SCRATCH_DIR')
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path(tempfile.gettempdir()) / f'kicad-engineering-{os.getuid()}').resolve()


def agent_root(root: Path) -> Path:
    """Project-scoped directory inside conversation/OS temp space for internal state, logs, backups, and scratch."""
    resolved = root.resolve()
    key = hashlib.sha256(str(resolved).encode()).hexdigest()[:12]
    slug = ''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in resolved.name) or 'project'
    d = scratch_base() / f'{slug}-{key}'
    d.mkdir(parents=True, exist_ok=True)
    return d


def scratch_file(root: Path, *parts: str) -> Path:
    p = agent_root(root).joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def boundary(root: Path, path: str | Path, allow_scratch: bool = False) -> Path:
    root = root.resolve()
    p = Path(path)
    p = (root / p).resolve() if not p.is_absolute() else p.resolve()
    if p.is_relative_to(root):
        return p
    if allow_scratch and p.is_relative_to(agent_root(root)):
        return p
    raise EngineeringError(f'Path escapes project boundary: {p}')


def assert_closed(path: Path) -> None:
    """Conservative: KiCad locks OR a process using this project block file writes."""
    path = path.resolve()
    lock_paths = [*path.parent.glob('*.lck'), *path.parent.glob('.*.lck')]
    if lock_paths:
        raise Conflict(f'KiCad lock present: {lock_paths}. Save and close affected editors first; stale locks require inspection.')
    for p in processes():
        for arg in p['args'][1:]:
            if arg and not arg.startswith('-'):
                a = Path(arg)
                if a.is_absolute() and a.parent.resolve() == path.parent:
                    raise Conflict(f'KiCad process {p["pid"]} may be editing this project. Save and close it first.')


@contextmanager
def project_lock(root: Path) -> Iterator[None]:
    d = agent_root(root)
    d.mkdir(parents=True, exist_ok=True)
    with (d / 'operation.lock').open('a') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise Conflict('Another engineering operation owns this project') from e
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def atomic_write(path: Path, data: bytes, expected: str | None,
                 validator: Callable[[Path], None] | None = None,
                 project_root: Path | None = None) -> Path | None:
    path.parent.mkdir(parents=True, exist_ok=True)
    assert_closed(path)
    if digest(path) != expected:
        raise Conflict(f'External modification detected: {path}')
    fd, name = tempfile.mkstemp(prefix='.' + path.stem + '-', suffix=path.suffix, dir=path.parent)
    candidate = Path(name)
    backup = None
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if validator:
            validator(candidate)
        assert_closed(path)
        if digest(path) != expected:
            raise Conflict(f'File changed during validation: {path}')
        if path.exists():
            backup_root = agent_root(project_root or path.parent) / 'backups'
            backup = backup_root / (str(uuid.uuid4()) + path.suffix)
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(path.read_bytes())
            candidate.chmod(path.stat().st_mode & 0o777)
        os.replace(candidate, path)
        dirfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        candidate.unlink(missing_ok=True)
    return backup


def record(root: Path, result: dict) -> None:
    p = agent_root(root) / 'history.jsonl'
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a') as f:
        f.write(json.dumps(result, default=str) + '\n')


def result(operation: str, document: Path | None = None) -> dict:
    return {'operation_id':str(uuid.uuid4()), 'operation':operation, 'timestamp':stamp(),
            'success':False, 'backend':None, 'affected_document':str(document) if document else None,
            'modified_objects':[], 'errors':[], 'warnings':[], 'artifacts':[],
            'screenshots':[], 'verification':{}, 'recovery_actions':[]}
