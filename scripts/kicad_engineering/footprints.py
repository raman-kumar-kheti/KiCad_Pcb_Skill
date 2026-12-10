from __future__ import annotations
import math
from pathlib import Path
from . import sexpr as s
from .state import atomic_write,digest
from .runtime import pcbnew_module
from .errors import EngineeringError


def inspect(path: Path) -> dict:
    tree=s.load(path);pads=[]
    for p in s.children(tree,'pad'):
        pads.append({'number':p[1],'type':p[2],'shape':p[3], 'at':[float(v) for v in s.child(p,'at')[1:]],
                     'size':[float(v) for v in s.child(p,'size')[1:]],'drill':s.value(p,'drill')})
    overlaps=[]
    for i,a in enumerate(pads):
        for b in pads[i+1:]:
            # Conservative rotated bounding-circle screening; exact clearance is KiCad DRC.
            ra=math.hypot(*a['size'])/2;rb=math.hypot(*b['size'])/2
            if a['number']!=b['number'] and math.dist(a['at'][:2],b['at'][:2]) < ra+rb:
                overlaps.append([a['number'],b['number']])
    return {'name':tree[1], 'pads':pads,'possible_pad_overlaps':overlaps,
            'overlap_method':'conservative circumscribed circles; confirm with DRC'}


def create(path: Path, spec: dict) -> dict:
    if path.exists(): raise EngineeringError('Footprint already exists')
    if not spec.get('source'): raise EngineeringError('Verified dimensions/source required')
    name=spec['name'];w,h=spec['body_mm']; margin=spec.get('courtyard_margin',0.25)
    tree=s.node('footprint',name,s.node('version',20221018),s.node('generator',s.Atom('kicad_engineering')),
                s.node('layer','F.Cu'),s.node('descr',spec['source']))
    for typ,text,y,layer in [('reference','REF**',-h/2-2,'F.SilkS'),('value',name,h/2+2,'F.Fab')]:
        tree.append(s.node('fp_text',s.Atom(typ),text,s.node('at',0,y),s.node('layer',layer),s.node('effects',s.node('font',s.node('size',1,1),s.node('thickness',0.15)))))
    bounds=[-w/2,-h/2,w/2,h/2]
    for p in spec['pads']:
        typ=p['type']; shape=p.get('shape','rect'); sx,sy=p['size'];x,y=p['at']
        if typ not in {'smd','thru_hole','np_thru_hole'} or shape not in {'rect','circle','oval','roundrect'}:
            raise EngineeringError('Unsupported pad type/shape')
        if min(sx,sy)<=0: raise EngineeringError('Pad dimensions must be positive')
        pad=s.node('pad',str(p.get('number','')),s.Atom(typ),s.Atom(shape),s.node('at',x,y,p.get('angle',0)),s.node('size',sx,sy))
        if typ!='smd':
            drill=p['drill']
            if not 0<drill<=min(sx,sy) or (typ=='thru_hole' and drill==min(sx,sy)): raise EngineeringError('Drill must fit inside pad with an annular ring for plated holes')
            pad.append(s.node('drill',drill))
        pad.append(s.node('layers',*(['F.Cu','F.Paste','F.Mask'] if typ=='smd' else ['*.Cu','*.Mask'])))
        if shape=='roundrect':pad.append(s.node('roundrect_rratio',0.25))
        for key in ['solder_mask_margin','solder_paste_margin','solder_paste_margin_ratio']:
            if key in p: pad.append(s.node(key,p[key]))
        tree.append(pad)
        radius=math.hypot(sx,sy)/2
        bounds=[min(bounds[0],x-radius),min(bounds[1],y-radius),max(bounds[2],x+radius),max(bounds[3],y+radius)]
    for layer,width,box in [('F.Fab',0.1,[-w/2,-h/2,w/2,h/2]),('F.CrtYd',0.05,[bounds[0]-margin,bounds[1]-margin,bounds[2]+margin,bounds[3]+margin])]:
        tree.append(s.node('fp_rect',s.node('start',*box[:2]),s.node('end',*box[2:]),s.node('stroke',s.node('width',width),s.node('type',s.Atom('default'))),s.node('fill',s.Atom('none')),s.node('layer',layer)))
    for line in spec.get('silkscreen',[]):
        tree.append(s.node('fp_line',s.node('start',*line[0]),s.node('end',*line[1]),s.node('stroke',s.node('width',0.12),s.node('type',s.Atom('default'))),s.node('layer','F.SilkS')))
    for model in spec.get('models',[]):
        tree.append(s.node('model',model['path'],s.node('offset',s.node('xyz',*model.get('offset',[0,0,0]))),s.node('scale',s.node('xyz',1,1,1)),s.node('rotate',s.node('xyz',*model.get('rotate',[0,0,0])))))
    pcb=pcbnew_module()
    def validate(candidate):
        s.load(candidate)
        if pcb.FootprintLoad(str(candidate.parent),candidate.stem) is None:raise EngineeringError('KiCad could not load generated footprint')
    atomic_write(path,(s.dumps(tree)+'\n').encode(),None,validate)
    return inspect(path)
