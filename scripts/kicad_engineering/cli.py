from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
from .errors import EngineeringError
from .state import boundary,result,record,project_lock,agent_root,scratch_file


def parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(description='Version-aware local KiCad engineering. All distances mm, angles degrees. JSON results; no MCP.')
    p.add_argument('--project',type=Path,default=Path.cwd(),help='Project root; every output is confined here')
    p.add_argument('--mode',choices=['headless','live','batch'],default='headless')
    p.add_argument('--request-id',help='Idempotency key. Same request returns its recorded result; failed requests are not retried.')
    p.add_argument('--approve-destructive',action='store_true',help='Use only after the user authorizes removal, rename, restore or overwrite')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor');sub.add_parser('capabilities')
    for name in ['project','schematic','pcb','library','component','symbol','footprint','route','app','gui','ipc','visual']:
        q=sub.add_parser(name);q.add_argument('action');q.add_argument('--file',type=Path);q.add_argument('--spec',type=Path,help='JSON operation arguments / batch');q.add_argument('--name');q.add_argument('--output',type=Path);q.add_argument('--window')
    q=sub.add_parser('validate');q.add_argument('kind',choices=['erc','erc-gui','drc','structure','parity']);q.add_argument('file',type=Path);q.add_argument('--output',type=Path);q.add_argument('--netlist',type=Path)
    q=sub.add_parser('export');q.add_argument('format');q.add_argument('file',type=Path);q.add_argument('--output',type=Path);q.add_argument('--layers');q.add_argument('--schematic',type=Path)
    q=sub.add_parser('screenshot');q.add_argument('--window');q.add_argument('--output',type=Path);q.add_argument('--editor',default='');q.add_argument('--description',default='');q.add_argument('--region',type=int,nargs=4)
    q=sub.add_parser('refresh');q.add_argument('--file',type=Path,required=True);q.add_argument('--spec',type=Path,help='Optional JSON: {"editor":"pcb","mode":"auto","zoom_fit":true,"screenshot":"artifacts/view.png"}')
    sub.add_parser('checkpoint')
    q=sub.add_parser('restore');q.add_argument('id')
    q=sub.add_parser('simulate');q.add_argument('file',type=Path);q.add_argument('--output',type=Path,required=True);q.add_argument('--timeout',type=float,default=120)
    q=sub.add_parser('run-script');q.add_argument('file',type=Path);q.add_argument('--timeout',type=float,default=60)
    return p


def dispatch(a,root: Path,res: dict) -> dict:
    file=boundary(root,a.file,allow_scratch=True) if getattr(a,'file',None) else None
    output=boundary(root,a.output,allow_scratch=True) if getattr(a,'output',None) else None
    spec=json.loads(a.spec.read_text()) if getattr(a,'spec',None) else {}
    res['affected_document']=str(file) if file else None
    cmd=a.command;res['backend']='file'
    if cmd in {'doctor','capabilities'}:
        from .doctor import diagnose
        res['backend']='probe';return diagnose()
    if cmd=='project':
        from . import project as p
        if a.action=='create':return p.create(root,a.name or root.name)
        if a.action=='inspect':return p.inspect(root)
        if a.action=='rename':return p.rename(root,spec['old'],spec['new'],a.approve_destructive)
        if a.action=='configure':p.configure(file,**spec);return {'saved':str(file)}
        if a.action=='archive':return p.archive(root,output)
        if a.action=='duplicate':return p.duplicate(file,output)
        if a.action=='move':return p.move(file,output,a.approve_destructive)
        if a.action=='import':return p.import_archive(file,output)
    if cmd=='schematic':
        from .schematic import Schematic
        s=Schematic(file,a.action=='create')
        if a.action=='inspect':return s.inspect()
        if a.action=='pins':return {'pins':s.pins(**spec)}
        if a.action in {'create','apply'}:
            ids=[]
            for operation in spec if isinstance(spec,list) else []:
                op=dict(operation);name=op.pop('op')
                if name not in {'place','property','transform','duplicate','wire','marker','add_sheet','delete','page','bus_entry','graphic','rename_sheet'}:raise EngineeringError(f'Unknown schematic operation {name}')
                if name=='delete' and not a.approve_destructive:raise EngineeringError('Deletion requires authorization')
                ids.append(getattr(s,name)(**op))
            backup=s.save();res['modified_objects']=ids
            if backup:res['recovery_actions'].append({'backup':str(backup)})
            return s.inspect()
    if cmd=='pcb':
        if a.mode=='live':
            if a.action!='move':raise EngineeringError('Live IPC CLI adapter currently supports move; use the Python IPC transaction interface for other supported methods')
            from .ipc import IPC
            res['backend']='ipc';return IPC().move(file,**spec)
        from .pcb import PCB
        b=PCB(file,a.action=='create');res['backend']='pcbnew'
        if a.action=='inspect':return b.inspect()
        if a.action in {'create','apply','move','sync'}:
            if a.action=='apply':res['modified_objects']=b.apply(spec,a.approve_destructive)
            if a.action=='move':res['modified_objects']=[b.move(**spec)]
            if a.action=='sync':
                from .routing import synchronize_new_board
                net=json.loads(boundary(root,spec['netlist'],allow_scratch=True).read_text());synchronize_new_board(b,net,spec['placements'])
            backup=b.save()
            if backup:res['recovery_actions'].append({'backup':str(backup)})
            return b.inspect()
    if cmd=='library':
        from .libraries import search,register
        if a.action=='search':res['backend']='library';return {'matches':search(project=root,**spec)}
        if a.action=='register':return {'table':str(register(root,a.name,file,spec.get('kind','symbol')))}
    if cmd=='component':
        from .components import match
        if a.action=='match':return match(project=root,**spec)
    if cmd=='symbol':
        from . import symbols
        if a.action=='create':return symbols.create(file,spec)
        if a.action=='rename':
            if not a.approve_destructive:raise EngineeringError('Rename requires authorization')
            symbols.rename(file,**spec);return {'saved':str(file)}
    if cmd=='footprint':
        from . import footprints
        if a.action=='create':return footprints.create(file,spec)
        if a.action=='inspect':return footprints.inspect(file)
    if cmd=='validate':
        from .validation import check,compare_netlist
        if a.kind=='erc-gui':
            from .gui_validation import erc
            data=erc(file,output,root);res['backend']='gui-erc';res['verification']=data;return data
        if a.kind=='structure':
            from .schematic import Schematic
            data=Schematic(file).inspect();data['passed']=not data['duplicate_reference_units'];data['scope']='Structure only; not ERC'
            out=output or scratch_file(root,'artifacts',f'structure-{res["operation_id"]}.json')
            if out.exists():raise EngineeringError('Output exists')
            out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(data,indent=2));return data
        if a.kind=='parity':
            from .pcb import PCB
            data=compare_netlist(PCB(file).inspect(),json.loads(boundary(root,a.netlist,allow_scratch=True).read_text()))
        else:
            out=output or scratch_file(root,'artifacts',f'{a.kind}-{res["operation_id"]}.txt')
            data=check(a.kind,file,out)
        res['backend']=data.get('backend','structured');res['verification']=data
        if not data['passed']:res['warnings'].append('Engineering violations remain; inspect report')
        return data
    if cmd=='export':
        from .export import export,bom,manufacturing
        from .validation import netlist
        res['backend']='cli'
        if a.format=='netlist':
            out=output or scratch_file(root,'artifacts',f'netlist-{res["operation_id"]}.xml')
            return netlist(file,out)
        if output is None:raise EngineeringError(f'--output is required for export {a.format}')
        if a.format=='manufacturing':return manufacturing(file,output,boundary(root,a.schematic) if a.schematic else None)
        if a.format=='bom':return bom(file,output)
        return export(file,a.format,output,a.layers)
    if cmd=='route':
        from . import routing
        res['backend']='pcbnew'
        if a.action=='dsn':
            out=output or scratch_file(root,'artifacts',f'board-{res["operation_id"]}.dsn')
            return routing.export_dsn(file,out)
        if a.action=='autoroute':return routing.autoroute(file,output,Path(spec['jar']),spec.get('timeout',300))
        if a.action=='between':
            from .pcb import PCB
            b=PCB(file);ids=routing.route_between(b,**spec);b.save();return {'tracks':ids,'routing_verified':False,'next':'Run DRC and parity'}
    if cmd=='app':
        from .application import launch,save_close
        from .gui import X11
        res['backend']='gui'
        if a.action=='launch':return launch(file,spec.get('editor','pcb'),root)
        if a.action=='windows':return {'windows':X11().windows()}
        if a.action=='save-close':return save_close(a.window,file)
        if a.action in {'legacy-move','import-session'}:
            from .live_gui import execute
            return execute(file,'move' if a.action=='legacy-move' else 'import_session',spec,root)
        if a.action=='open-tool':
            from .gui import Accessibility
            gui=X11();w=gui.inspect(a.window)
            labels={'3d':'3D Viewer','footprint':'Footprint Editor','symbol':'Symbol Editor',
                    'drc':'Design Rules Checker','erc':'Electrical Rules Checker','board-setup':'Board Setup...',
                    'footprint-libraries':'Manage Footprint Libraries...','symbol-libraries':'Manage Symbol Libraries...'}
            tool=spec['tool']
            if tool not in labels:raise EngineeringError('Unknown editor tool')
            return Accessibility().named_action(w['title'],labels[tool])
    if cmd=='gui':
        from .gui import X11,Accessibility
        res['backend']='gui'
        if a.action=='tree':return {'controls':Accessibility().tree()}
        if a.action=='accessible':return Accessibility().act(**spec)
        gui=X11()
        if a.action=='key':return gui.key(a.window,spec['keys'])
        if a.action=='type':return gui.type(a.window,spec['text'])
        if a.action=='click':
            if not spec.get('screenshot'):raise EngineeringError('Coordinate clicks require a current screenshot path as evidence')
            from time import time
            evidence=boundary(root,spec.pop('screenshot'))
            if not evidence.is_file() or time()-evidence.stat().st_mtime>120:raise EngineeringError('Screenshot evidence missing or stale')
            return gui.click(a.window,**spec)
        if a.action=='window':return gui.manage(a.window,spec['action'])
    if cmd=='screenshot':
        from .screenshot import capture
        out=output or scratch_file(root,'screenshots',f'shot-{res["operation_id"]}.png')
        res['backend']='gui';data=capture(out,a.window,root.name,a.editor,res['operation_id'],a.description,a.region,project_root=root)
        res['screenshots']=[data['path']];return data
    if cmd=='ipc':
        from .ipc import IPC
        api=IPC(spec.get('socket'));res['backend']='ipc'
        if a.action=='inspect':return api.capabilities()
        if a.action=='move':spec.pop('socket',None);return api.move(file,**spec)
    if cmd=='visual':
        from .visual import record_review
        if a.action=='review':return record_review(file,project_root=root,**spec)
    if cmd=='refresh':
        from .refresh import refresh_editor
        data=refresh_editor(file,root,**spec)
        res['backend']=data.get('backend','gui-reload');res['screenshots']=data.get('screenshots',[]);return data
    if cmd=='checkpoint':
        from .recovery import checkpoint
        return checkpoint(root)
    if cmd=='restore':
        from .recovery import restore
        return restore(root,a.id,a.approve_destructive)
    if cmd=='simulate':
        from .simulation import simulate
        res['backend']='ngspice';return simulate(file,output,a.timeout)
    if cmd=='run-script':
        from .custom import execute
        res['backend']='bubblewrap';return execute(root,file,a.timeout)
    raise EngineeringError(f'Unsupported command/action: {cmd} {getattr(a,"action","")}. See references/cli-commands.md')


def main(argv: list[str] | None=None) -> None:
    args=parser().parse_args(argv);root=args.project.resolve()
    res=result(args.command);exitcode=0
    try:
        if not root.is_dir():raise EngineeringError('Create the project root directory before invoking kicadctl')
        if args.mode=='live' and args.command not in {'pcb','ipc','gui','app','screenshot','refresh','doctor','capabilities'}:
            raise EngineeringError('This operation has no verified live backend; use safe closed-document headless/batch mode')
        request=json.dumps(vars(args),sort_keys=True,default=str)
        if getattr(args,'spec',None):request+=args.spec.read_text()
        fingerprint=hashlib.sha256(request.encode()).hexdigest()
        with project_lock(root):
            if args.request_id:
                key=hashlib.sha256(args.request_id.encode()).hexdigest();cache=agent_root(root)/'requests'/f'{key}.json'
                if cache.exists():
                    old=json.loads(cache.read_text())
                    if old['fingerprint']!=fingerprint:raise EngineeringError('Idempotency key reused with different arguments')
                    print(json.dumps(old['result'],indent=2));raise SystemExit(0 if old['result']['success'] else 1)
                cache.parent.mkdir(parents=True,exist_ok=True)
                pending=dict(res,errors=[{'code':'incomplete','message':'Operation started but has no completed result. Inspect actual state before retry.'}])
                cache.write_text(json.dumps({'fingerprint':fingerprint,'result':pending},default=str))
            res['data']=dispatch(args,root,res)
            res['success']=True
            if isinstance(res['data'],dict):
                res['artifacts']=res['data'].get('artifacts',res['artifacts'])
                res['screenshots']=res['data'].get('screenshots',res['screenshots'])
                if res['data'].get('passed') is False:res['success']=False;exitcode=2
            if args.request_id:
                cache.parent.mkdir(parents=True,exist_ok=True);cache.write_text(json.dumps({'fingerprint':fingerprint,'result':res},default=str))
            record(root,res)
    except Exception as e:
        exitcode=1;res['errors'].append({'type':type(e).__name__,'code':getattr(e,'code','exception'),'message':str(e)})
        res['recovery_actions'].append('Inspect state before retrying; do not repeat non-idempotent mutations blindly')
        try:
            if root.is_dir():record(root,res)
            if args.request_id and 'cache' in locals() and cache.exists():
                prior=json.loads(cache.read_text())
                if prior['fingerprint']==fingerprint:cache.write_text(json.dumps({'fingerprint':fingerprint,'result':res},default=str))
        except OSError:pass
    print(json.dumps(res,indent=2,default=str))
    raise SystemExit(exitcode)
