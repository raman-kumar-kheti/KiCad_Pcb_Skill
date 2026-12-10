from __future__ import annotations
import json
from pathlib import Path
from .runtime import run
from .errors import EngineeringError


def parse_ascii_raw(path: Path) -> dict:
    text=path.read_text();lines=text.splitlines();variables=[];rows=[];nvars=None;state='header';current=[];complex_values=False;expected_points=None
    for line in lines:
        if line.startswith('Flags:'):complex_values='complex' in line
        if line.startswith('Title:') and rows:raise EngineeringError('Multiple plots in one raw file: run one analysis per invocation')
        if line.startswith('No. Points:'):expected_points=int(line.split(':',1)[1])
        if line.startswith('No. Variables:'):nvars=int(line.split(':',1)[1])
        elif line=='Variables:':state='variables'
        elif line=='Values:':state='values'
        elif state=='variables' and line.strip():
            parts=line.split();variables.append({'index':int(parts[0]),'name':parts[1],'type':parts[2]})
        elif state=='values' and line.strip():
            fields=line.split();raw=fields[-1]
            current.append([float(v) for v in raw.split(',')] if complex_values else float(raw))
            if len(current)==nvars:rows.append(current);current=[]
    if not variables or not rows or current:raise EngineeringError('Incomplete ngspice ASCII raw result')
    if expected_points is not None and expected_points!=len(rows):raise EngineeringError('ngspice raw point count mismatch')
    return {'variables':variables,'rows':rows,'points':len(rows),'complex':complex_values,'complex_encoding':'[real, imaginary]' if complex_values else None}


def simulate(netlist: Path,output: Path,timeout: float=120) -> dict:
    if output.exists():raise EngineeringError('Simulation output directory must be new')
    text=netlist.read_text()
    # SPICE .control can execute shell commands: require trusted custom scripts separately.
    directives={line.strip().split()[0].lower() for line in text.splitlines() if line.strip()}
    if directives & {'.control','shell','source'}:raise EngineeringError('Control/shell blocks require separate trusted-script review')
    if not directives & {'.op','.dc','.ac','.tran'}:raise EngineeringError('Specify .op, .dc, .ac or .tran analysis in the netlist')
    if len(directives & {'.op','.dc','.ac','.tran'})!=1:raise EngineeringError('Use one analysis per simulation invocation')
    output.mkdir(parents=True)
    raw=output/'results.raw';log=output/'ngspice.log'
    import os
    env=dict(os.environ);env['SPICE_ASCIIRAWFILE']='1'
    r=run(['ngspice','-b','-r',str(raw),'-o',str(log),str(netlist.resolve())],timeout=timeout,cwd=netlist.parent,env=env)
    if not raw.exists() or not raw.stat().st_size:raise EngineeringError('No simulation data; inspect ngspice log')
    logtext=log.read_text()
    if any(line.lower().startswith(('error','fatal')) for line in logtext.splitlines()):raise EngineeringError(logtext)
    result=parse_ascii_raw(raw);(output/'results.json').write_text(json.dumps(result,indent=2))
    return {'backend':'ngspice','command':r,'data':result,'artifacts':[str(raw),str(log),str(output/'results.json')]}
