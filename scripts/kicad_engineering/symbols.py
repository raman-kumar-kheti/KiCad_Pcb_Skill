from __future__ import annotations
from pathlib import Path
from . import sexpr as s
from .schematic import effects
from .state import atomic_write,digest
from .errors import EngineeringError

PIN_TYPES={'input','output','bidirectional','tri_state','passive','free','unspecified','power_in','power_out','open_collector','open_emitter','no_connect'}


def create(path: Path, spec: dict) -> dict:
    """Explicit pin geometry in mm; source is a datasheet or identified generic specification."""
    if not spec.get('source'):
        raise EngineeringError('A specification source is required')
    name=spec['name']; pins=spec['pins']
    if not pins: raise EngineeringError('At least one pin is required')
    numbers=[str(p['number']) for p in pins]
    if len(numbers)!=len(set(numbers)): raise EngineeringError('Duplicate pin numbers')
    tree=s.load(path) if path.exists() else s.node('kicad_symbol_lib',s.node('version',20211014),s.node('generator',s.Atom('kicad_engineering')))
    if any(x[1]==name for x in s.children(tree,'symbol')): raise EngineeringError(f'Symbol exists: {name}')
    obj=s.node('symbol',name,s.node('in_bom',s.Atom('yes')),s.node('on_board',s.Atom('yes')))
    for i,(k,v) in enumerate({'Reference':spec.get('reference','U'),'Value':name,'Footprint':spec.get('footprint',''),'Datasheet':spec['source']}.items()):
        obj.append(s.node('property',k,v,s.node('at',0,5+i*2.54,0),effects(hide=i>=2)))
    width,height=spec.get('body_mm',[10.16,10.16])
    obj.append(s.node('symbol',name+'_0_1',s.node('rectangle',s.node('start',-width/2,height/2),s.node('end',width/2,-height/2),
                s.node('stroke',s.node('width',0.254),s.node('type',s.Atom('default'))),s.node('fill',s.node('type',s.Atom('background'))))))
    for unit in sorted({p.get('unit',1) for p in pins}):
        part=s.node('symbol',f'{name}_{unit}_1')
        for pin in (p for p in pins if p.get('unit',1)==unit):
            typ=pin['type']
            if typ not in PIN_TYPES or pin.get('angle',0) not in (0,90,180,270): raise EngineeringError('Invalid pin type or angle')
            part.append(s.node('pin',s.Atom(typ),s.Atom('line'),s.node('at',*pin['at'],pin.get('angle',0)),s.node('length',pin.get('length',2.54)),
                        s.node('name',pin['name'],effects()),s.node('number',str(pin['number']),effects())))
        obj.append(part)
    tree.append(obj)
    atomic_write(path,(s.dumps(tree)+'\n').encode(),digest(path),s.load)
    return {'symbol':name,'pins':len(pins),'source':spec['source'],'path':str(path)}


def rename(path: Path, old: str, new: str) -> None:
    tree=s.load(path)
    if any(x[1]==new for x in s.children(tree,'symbol')): raise EngineeringError('Symbol name exists')
    obj=next((x for x in s.children(tree,'symbol') if x[1]==old),None)
    if obj is None: raise EngineeringError('Symbol not found')
    obj[1]=new
    for part in s.children(obj,'symbol'):
        part[1]=new+str(part[1])[len(old):]
    for entry in s.children(tree,'symbol'):
        if s.value(entry,'extends')==old: s.set_child(entry,'extends',new)
    atomic_write(path,(s.dumps(tree)+'\n').encode(),digest(path),s.load)
