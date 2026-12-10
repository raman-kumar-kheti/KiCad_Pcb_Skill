from __future__ import annotations
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from .runtime import run,cli_help,pcbnew_module,pcbnew_python
from .errors import EngineeringError,Unsupported


def netlist(schematic: Path,output: Path,format: str='kicadxml') -> dict:
    if output.exists():raise EngineeringError('Netlist output exists; choose a fresh artifact path')
    output.parent.mkdir(parents=True,exist_ok=True)
    r=run(['kicad-cli','sch','export','netlist','--format',format,'--output',str(output),str(schematic)])
    if not output.exists() or not output.stat().st_size:raise EngineeringError('Empty netlist')
    if format!='kicadxml':return {'path':str(output),'format':format,'command':r}
    tree=ET.parse(output).getroot()
    nets=[{'name':n.attrib['name'],'nodes':[dict(x.attrib) for x in n.findall('node')]} for n in tree.findall('./nets/net')]
    components=[{'reference':c.attrib['ref'],'value':c.findtext('value',''),'footprint':c.findtext('footprint',''),
                 'tstamps':c.findtext('tstamps',''),'sheetpath':c.find('sheetpath').attrib if c.find('sheetpath') is not None else {}} for c in tree.findall('./components/comp')]
    return {'path':str(output),'nets':nets,'components':components}


def parse_drc(text: str) -> dict:
    summaries=re.findall(r'\*\* Found (\d+) (DRC violations|unconnected pads|Footprint errors) \*\*',text)
    if len(summaries)!=3:raise EngineeringError('Unrecognized DRC report; refusing to infer pass')
    violations=[];current=None
    for line in text.splitlines():
        match=re.match(r'^\[([^]]+)\]:\s*(.*)',line)
        if match:
            current={'type':match.group(1),'description':match.group(2),'severity':'unknown','items':[]};violations.append(current)
        elif current and 'Severity:' in line:current['severity']=line.split('Severity:',1)[1].strip()
        elif current and line.strip().startswith('@('):current['items'].append(line.strip())
    counts={name:int(n) for n,name in summaries}
    return {'passed':all(v==0 for v in counts.values()),'counts':counts,'violations':violations,
            'by_type':dict(Counter(v['type'] for v in violations))}


def parse_erc(text: str) -> dict:
    match=re.search(r'ERC messages:\s*(\d+)\s+Errors\s+(\d+)\s+Warnings\s+(\d+)',text)
    if not match:raise EngineeringError('Unrecognized ERC report; cannot infer pass')
    total,errors,warnings=map(int,match.groups());violations=[];current=None
    for line in text.splitlines():
        m=re.match(r'^\[([^]]+)\]:\s*(.*)',line)
        if m:current={'type':m.group(1),'description':m.group(2),'items':[]};violations.append(current)
        elif current and 'Severity:' in line:current['severity']=line.split('Severity:',1)[1].strip()
        elif current and line.strip().startswith('@('):current['items'].append(line.strip())
    if len(violations)!=total:raise EngineeringError('ERC summary and entries disagree')
    return {'passed':total==0,'counts':{'messages':total,'errors':errors,'warnings':warnings},'violations':violations,'by_type':dict(Counter(v['type'] for v in violations))}


def check(kind: str,document: Path,output: Path) -> dict:
    if output.exists():raise EngineeringError('Report output exists; use a fresh output')
    output.parent.mkdir(parents=True,exist_ok=True)
    domain='pcb' if kind=='drc' else 'sch'
    if kind in cli_help(domain).split():
        helptext=cli_help(domain,kind)
        args=['kicad-cli',domain,kind,'--output',str(output)]
        if '--format' in helptext:args+=['--format','json']
        if '--exit-code-violations' in helptext:args+=['--exit-code-violations']
        r=run([*args,str(document)],allowed=(0,5))
        raw=output.read_text()
        if '--format' in helptext:
            report=json.loads(raw)
            groups={k:report[k] for k in ['violations','unconnected_items','schematic_parity'] if k in report}
            if kind=='erc' and 'sheets' in report:
                groups={'violations':[v for sh in report['sheets'] for v in sh.get('violations',[])]}
            if not groups:raise EngineeringError('Unknown JSON check schema')
            violations=[v for values in groups.values() for v in values]
            return {'backend':'cli','passed':r['returncode']==0 and not violations,'counts':{k:len(v) for k,v in groups.items()},'violations':violations,'report':str(output),'returncode':r['returncode']}
        report=parse_drc(raw);report.update(backend='cli',report=str(output),returncode=r['returncode']);return report
    if kind=='erc':raise Unsupported('Installed KiCad has no CLI ERC. Use the schematic editor ERC dialog and inspect/export its actual report. Structural checks are not ERC.')
    # Separate process isolates native exceptions/crashes and enforces a deadline.
    worker=Path(__file__).with_name('native_worker.py')
    r=run([pcbnew_python(),str(worker),'drc',str(document),str(output)],timeout=120)
    report=parse_drc(output.read_text());report.update(backend='pcbnew',report=str(output),returncode=r['returncode']);return report


def compare_netlist(board_info: dict,net_info: dict) -> dict:
    expected={(n['ref'],n['pin']):net['name'] for net in net_info['nets'] for n in net['nodes']}
    actual={(f['reference'],p['number']):p['net'] for f in board_info['footprints'] for p in f['pads']}
    mismatches=[{'reference':key[0],'pin':key[1],'expected':name,'actual':actual.get(key)} for key,name in expected.items() if actual.get(key)!=name]
    extra=[{'reference':k[0],'pin':k[1],'net':v} for k,v in actual.items() if v and k not in expected]
    return {'passed':not mismatches and not extra,'mismatches':mismatches,'unexpected_connections':extra}
