from __future__ import annotations
import inspect
from contextlib import contextmanager
from pathlib import Path
from .errors import Unsupported,EngineeringError


class IPC:
    """Verified kicad-python 0.3.0 signatures. Requires a KiCad 9+ server.

    Runtime checks reject API drift; never replay a failed mutation automatically.
    """
    def __init__(self,socket: str | None=None,timeout_ms: int=2000):
        try:
            from kipy import KiCad
        except ImportError as e:raise Unsupported('Install optional kicad-python==0.3.0') from e
        self.client=KiCad(socket_path=socket,client_name='kicad-engineering',timeout_ms=timeout_ms)
        try:self.client.ping();self.version=self.client.get_version();self.board=self.client.get_board()
        except Exception as e:raise Unsupported(f'No reachable PCB IPC server: {e}. KiCad 7/8 have no native IPC.') from e
        required=['begin_commit','push_commit','drop_commit','get_footprints','update_items','save']
        missing=[name for name in required if not callable(getattr(self.board,name,None))]
        if missing:raise Unsupported(f'IPC adapter methods unavailable: {missing}')

    def capabilities(self) -> dict:
        return {'version':str(self.version),'document':str(self.board.document),
                'methods':{name:str(inspect.signature(getattr(self.board,name))) for name in dir(self.board)
                           if not name.startswith('_') and callable(getattr(self.board,name))}}

    def ensure_document(self,path: Path) -> None:
        doc=self.board.document
        filename=getattr(doc,'board_filename',None)
        if filename is None:
            # Inspected protobuf DocumentSpecifier uses board_filename; fail closed on drift.
            raise Unsupported('Cannot verify IPC active document identity with this library')
        if Path(filename).resolve()!=path.resolve():raise EngineeringError(f'Active IPC board {filename} differs from {path}')

    @contextmanager
    def transaction(self,message: str):
        commit=self.board.begin_commit()
        try:
            yield self.board
        except Exception:
            self.board.drop_commit(commit)
            raise
        else:self.board.push_commit(commit,message)

    def move(self,document: Path,reference: str,x: float,y: float,save: bool=False) -> dict:
        from kipy.geometry import Vector2
        self.ensure_document(document)
        matches=[f for f in self.board.get_footprints() if f.reference_field.text.value==reference]
        if len(matches)!=1:raise EngineeringError(f'Expected one IPC footprint {reference}')
        fp=matches[0];target=Vector2.from_xy_mm(x,y)
        if fp.locked:raise EngineeringError('IPC footprint is locked')
        with self.transaction(f'Move {reference}') as board:
            fp.position=target
            updated=board.update_items([fp])
            if len(updated)!=1 or updated[0].position!=target:raise EngineeringError('IPC server did not accept requested position')
        observed=next(f for f in self.board.get_footprints() if f.id==fp.id)
        if observed.position!=target:raise EngineeringError('IPC readback mismatch after commit')
        if save:self.board.save()
        return {'backend':'ipc','reference':reference,'position_mm':[x,y],'verified':True,'saved':save,'undo':'one native commit'}

    def save(self) -> None:
        self.board.save()
