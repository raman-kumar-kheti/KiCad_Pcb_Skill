from __future__ import annotations
import json
import sys
from pathlib import Path
from .pcb import PCB
from .runtime import run,pcbnew_python
from .validation import check
from .errors import EngineeringError,Unsupported


def route_between(board: PCB,start: tuple[str,str],end: tuple[str,str],
                  waypoints: list[list[float]] | None=None,width: float=0.25,layer: str='F.Cu') -> list:
    def pad(item):
        pads=[p for p in board.footprint(item[0]).Pads() if p.GetNumber()==item[1]]
        if len(pads)!=1:raise EngineeringError(f'Expected one pad at {item}')
        return pads[0]
    a,b=pad(start),pad(end)
    if a.GetNetCode()==0 or a.GetNetCode()!=b.GetNetCode():raise EngineeringError('Endpoints must share an assigned net')
    xy=lambda p:[board.p.ToMM(p.GetPosition().x),board.p.ToMM(p.GetPosition().y)]
    return board.track(a.GetNetname(),[xy(a),*(waypoints or []),xy(b)],width,layer)


def export_dsn(board: Path,output: Path,clearance_margin_mm: float=0.05) -> dict:
    if output.exists():raise EngineeringError('DSN output exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    r=run([pcbnew_python(),str(Path(__file__).with_name('native_worker.py')),'dsn',str(board),str(output)],timeout=120)
    if not output.exists() or output.stat().st_size==0:raise EngineeringError('DSN export empty')
    if clearance_margin_mm<0:raise EngineeringError('Routing safety margin cannot be negative')
    if clearance_margin_mm:
        from . import sexpr as s
        tree=s.parse(output.read_text(),specctra=True)
        if s.value(tree,'unit')!='um':raise Unsupported('DSN margin adapter currently requires native KiCad micrometre units')
        for n in s.walk(tree):
            if n and n[0]=='clearance':n[1]=float(n[1])+1000*clearance_margin_mm
        output.write_text(s.dumps(tree)+'\n')
    return {'dsn':str(output),'command':r,'routing_clearance_margin_mm':clearance_margin_mm}


def autoroute(board: Path,output: Path,jar: Path,timeout: float=300) -> dict:
    if not jar.is_file():raise Unsupported('Provide a locally installed, trusted Freerouting JAR')
    if output.exists():raise EngineeringError('Routing output directory must be new')
    output.mkdir(parents=True)
    dsn=output/'board.dsn';ses=output/'board.ses';export_dsn(board,dsn)
    # Verified Freerouting 1.9.0 options; it needs an X11 display even for batch routing.
    r=run(['java','-jar',str(jar),'-de',str(dsn),'-do',str(ses),'-da','-dct','1','-mp','20'],timeout=timeout)
    if not ses.exists() or not ses.stat().st_size:raise EngineeringError('Router returned no session')
    return {'backend':'freerouting','session':str(ses),'command':r,'routing_verified':False,
            'next':'Import SES in the PCB editor using File > Import > Specctra Session, save, run DRC and compare netlist. KiCad 7 ImportSpecctraSES needs the in-process editor.'}


def import_session_live(session: Path) -> dict:
    """Call only from KiCad's Python console/action plugin, never an offline process."""
    from .runtime import pcbnew_module
    p=pcbnew_module();b=p.GetBoard()
    if b is None or not b.GetFileName():raise Unsupported('SES import requires the PCB editor Python process')
    if not p.ImportSpecctraSES(str(session)):raise EngineeringError('SES import failed')
    p.Refresh()
    return {'imported':str(session),'routing_verified':False,'next':'Save and run DRC/connectivity verification'}


def synchronize_new_board(board: PCB,netlist: dict,placements: dict) -> dict:
    if list(board.board.GetFootprints()):raise EngineeringError('Netlist import currently requires an empty board; use GUI Update PCB from Schematic for existing layouts')
    for comp in netlist['components']:
        ref=comp['reference']
        if not comp['footprint']:raise EngineeringError(f'No footprint assigned to {ref}')
        if ref not in placements:raise EngineeringError(f'No placement specified for {ref}')
    ids=[]
    for comp in netlist['components']:
        ref=comp['reference'];pos=placements[ref]
        nets={node['pin']:net['name'] for net in netlist['nets'] for node in net['nodes'] if node['ref']==ref}
        sheet=comp['sheetpath'].get('tstamps','/');stamp=comp['tstamps'].split()[0] if comp['tstamps'] else ''
        path=sheet.rstrip('/')+'/'+stamp if stamp else None
        ids.append(board.add_footprint(comp['footprint'],ref,pos['at'],comp['value'],pos.get('angle',0),nets,path))
    return {'added':ids}
