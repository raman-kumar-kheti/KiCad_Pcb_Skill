from __future__ import annotations
import json
import shutil
import tempfile
import zipfile
from pathlib import Path
from .schematic import Schematic
from .pcb import PCB
from . import sexpr as s
from .state import atomic_write,digest,assert_closed,boundary
from .errors import EngineeringError


def create(root: Path,name: str) -> dict:
    if not name or Path(name).name!=name or name in {'.','..'}:raise EngineeringError('Project name must be one filename stem')
    root.mkdir(parents=True,exist_ok=True)
    paths=[root/(name+suffix) for suffix in ['.kicad_pro','.kicad_sch','.kicad_pcb']]
    if any(p.exists() for p in paths):raise EngineeringError('Project already exists')
    pro={'meta':{'filename':name+'.kicad_pro','version':1},'text_variables':{},
         'net_settings':{'classes':[{'name':'Default','clearance':0.2,'track_width':0.25,'via_diameter':0.6,'via_drill':0.3,'diff_pair_width':0.2,'diff_pair_gap':0.25,'diff_pair_via_gap':0.25,'microvia_diameter':0.3,'microvia_drill':0.1}], 'meta':{'version':3}},
         'board':{'design_settings':{'rules':{'min_clearance':0.2,'min_track_width':0.2}}}}
    atomic_write(paths[0],json.dumps(pro,indent=2).encode(),None)
    Schematic(paths[1],True).save();PCB(paths[2],True).save()
    return {'files':[str(p) for p in paths]}


def inspect(root: Path) -> dict:
    return {'root':str(root.resolve()),'projects':[str(p) for p in root.glob('*.kicad_pro')],
            'schematics':[str(p) for p in root.rglob('*.kicad_sch') if '.kicad-agent' not in p.parts],
            'boards':[str(p) for p in root.glob('*.kicad_pcb')],
            'libraries':[str(p) for p in root.glob('*lib-table')]}


def configure(path: Path,variables: dict | None=None,net_classes: list | None=None,rules: dict | None=None) -> None:
    sha=digest(path);data=json.loads(path.read_text())
    if variables:data.setdefault('text_variables',{}).update(variables)
    if net_classes is not None:
        if len({n['name'] for n in net_classes})!=len(net_classes):raise EngineeringError('Duplicate net class names')
        data.setdefault('net_settings',{})['classes']=net_classes
    if rules:data.setdefault('board',{}).setdefault('design_settings',{}).setdefault('rules',{}).update(rules)
    atomic_write(path,json.dumps(data,indent=2).encode(),sha,lambda p:json.loads(p.read_text()))


def rename(root: Path,old: str,new: str,approved: bool=False) -> dict:
    if not approved:raise EngineeringError('Rename requires --approve-destructive after user authorization')
    if not new or Path(new).name!=new or new in {'.','..'}:raise EngineeringError('Invalid new name')
    src=boundary(root,old+'.kicad_pro')
    if not src.exists():raise EngineeringError('Source project missing')
    for p in root.iterdir():assert_closed(p)
    suffixes=['.kicad_pro','.kicad_sch','.kicad_pcb','.kicad_dru','.kicad_prl']
    mapping={old+ext:new+ext for ext in suffixes if (root/(old+ext)).exists()}
    if any((root/n).exists() for n in mapping.values()):raise EngineeringError('Destination file exists')
    from .recovery import checkpoint
    cp=checkpoint(root)
    # Preserve UUIDs and rename semantic project-instance names and sheet file references.
    for p in root.rglob('*.kicad_sch'):
        if '.kicad-agent' in p.parts:continue
        tree=s.load(p)
        for n in s.walk(tree):
            if n[0]=='project' and len(n)>1 and n[1]==old:n[1]=new
            if n[0]=='property' and len(n)>2 and n[1] in {'Sheetfile','Sheet file'} and n[2] in mapping:n[2]=mapping[n[2]]
        atomic_write(p,(s.dumps(tree)+'\n').encode(),digest(p),s.load)
    data=json.loads(src.read_text());data.setdefault('meta',{})['filename']=new+'.kicad_pro'
    atomic_write(src,json.dumps(data,indent=2).encode(),digest(src))
    for a,b in mapping.items():(root/a).rename(root/b)
    return {'renamed':mapping,'checkpoint':cp['id']}


def duplicate(root: Path,destination: Path) -> dict:
    root=root.resolve();destination=destination.resolve()
    if destination.exists() or destination.is_relative_to(root):raise EngineeringError('Copy destination must be new and outside source')
    for p in root.rglob('*'):
        if p.is_symlink():raise EngineeringError('Project copy refuses symlinks')
        if p.is_file() and '.kicad-agent' not in p.parts:assert_closed(p)
    shutil.copytree(root,destination,ignore=shutil.ignore_patterns('.kicad-agent','.git','*.lck'))
    return inspect(destination)


def archive(root: Path,output: Path) -> dict:
    if output.exists():raise EngineeringError('Archive destination exists')
    files=[]
    for p in root.rglob('*'):
        if p.resolve()==output.resolve() or '.kicad-agent' in p.relative_to(root).parts:continue
        if p.is_symlink():raise EngineeringError('Archive refuses symlinks')
        if p.is_file():assert_closed(p);files.append(p)
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,p.relative_to(root))
    return {'archive':str(output),'files':len(files)}


def move(root: Path,destination: Path,approved: bool=False) -> dict:
    if not approved:raise EngineeringError('Moving a project requires destructive authorization')
    root=root.resolve();destination=destination.resolve()
    if destination.exists() or destination.is_relative_to(root):raise EngineeringError('Move destination must be new and outside source')
    for p in root.rglob('*'):
        if p.is_symlink():raise EngineeringError('Move refuses symlinks; inspect library dependencies first')
        if p.is_file() and '.kicad-agent' not in p.parts:assert_closed(p)
    from .recovery import checkpoint
    cp=checkpoint(root);shutil.move(str(root),str(destination))
    return {'destination':str(destination),'checkpoint':cp['id'],'project':inspect(destination)}


def import_archive(archive: Path,destination: Path) -> dict:
    if destination.exists():raise EngineeringError('Import requires a new directory')
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist())>512*1024*1024:raise EngineeringError('Archive exceeds 512 MiB')
        for i in z.infolist():
            boundary(destination,i.filename)
            if (i.external_attr>>16)&0o170000==0o120000:raise EngineeringError('Archive symlink rejected')
        destination.mkdir(parents=True)
        z.extractall(destination)
    return inspect(destination)
