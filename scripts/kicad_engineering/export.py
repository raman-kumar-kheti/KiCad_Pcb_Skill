from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path
from .runtime import run,cli_help
from .validation import netlist
from .state import stamp
from .errors import EngineeringError,Unsupported


def export(document: Path,format: str,output: Path,layers: str | None=None) -> dict:
    domain='sch' if document.suffix=='.kicad_sch' else 'pcb'
    if format not in cli_help(domain,'export').split():
        # Help lists commands in a {...} usage too; use lines rather than substrings.
        available={line.split()[0] for line in cli_help(domain,'export').splitlines() if line.strip()}
        if format not in available:raise Unsupported(f'{domain} export {format} absent in installed CLI')
    if output.exists():raise EngineeringError('Export output exists; use a new artifact path')
    output.parent.mkdir(parents=True,exist_ok=True)
    directory=format in {'gerbers','drill'} or (domain=='sch' and format=='svg')
    if directory:output.mkdir(parents=True)
    args=['kicad-cli',domain,'export',format,'--output',str(output)+('/' if directory else '')]
    if layers:args+=['--layers',layers]
    if format=='pos':args+=['--format','csv','--units','mm']
    command=run([*args,str(document)],timeout=180)
    paths=list(output.rglob('*')) if output.is_dir() else [output]
    files=[p for p in paths if p.is_file()]
    if not files or any(p.stat().st_size==0 for p in files):raise EngineeringError(f'Export produced no data: {format}')
    return {'format':format,'artifacts':[str(p) for p in files],'command':command}


def bom(schematic: Path,output: Path) -> dict:
    if output.exists():raise EngineeringError('BOM output exists')
    import tempfile
    from .state import scratch_file
    net_out=scratch_file(schematic.parent,'bom',output.stem+'.net.xml')
    if net_out.exists():
        with tempfile.TemporaryDirectory(prefix='kicad-bom-') as td:
            net=netlist(schematic,Path(td)/'net.xml')
    else:
        net=netlist(schematic,net_out)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['reference','value','footprint']);w.writeheader()
        for c in net['components']:w.writerow({k:c[k] for k in w.fieldnames})
    return {'artifacts':[str(output)],'rows':len(net['components'])}


def manufacturing(board: Path,output: Path,schematic: Path | None=None) -> dict:
    if output.exists():raise EngineeringError('Manufacturing directory must be new to avoid stale artifacts')
    output.mkdir(parents=True)
    from .validation import check
    drc=check('drc',board,output/'drc.txt')
    # Draft exports allowed with findings; manifest explicitly prevents a false release claim.
    operations=[export(board,'gerbers',output/'gerbers',layers='F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts'),
                export(board,'drill',output/'drill'),export(board,'pos',output/'positions.csv'),
                export(board,'pdf',output/'board.pdf',layers='F.Cu,B.Cu,Edge.Cuts')]
    erc={'passed':False,'available':False,'reason':'No schematic provided'}
    if schematic:
        operations.extend([bom(schematic,output/'bom.csv'),export(schematic,'pdf',output/'schematic.pdf')])
        try:erc=check('erc',schematic,output/'erc.json')
        except Unsupported as e:erc={'passed':False,'available':False,'reason':str(e)}
    files=[p for p in output.rglob('*') if p.is_file()]
    manifest={'created':stamp(),'board':str(board),'drc':drc,'erc':erc,
              'engineering_release_verified':bool(drc['passed'] and erc['passed']),
              'status':'engineering demonstration; fabrication review required',
              'files':[{'path':str(p.relative_to(output)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return {'manifest':str(output/'manifest.json'),'artifacts':[str(p) for p in files],'verification':manifest}
