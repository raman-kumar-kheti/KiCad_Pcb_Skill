from __future__ import annotations
import copy
import math
import uuid
from collections import Counter
from pathlib import Path
from . import sexpr as s
from .libraries import get_symbol
from .state import atomic_write, digest
from .errors import EngineeringError, Unsupported


def uid() -> str:
    return str(uuid.uuid4())


def effects(size: float = 1.27, hide: bool = False) -> list:
    return s.node('effects',s.node('font',s.node('size',size,size)), *([s.Atom('hide')] if hide else []))


class Schematic:
    def __init__(self, path: Path, create: bool = False):
        self.path = Path(path).resolve()
        self.original = digest(self.path)
        if create and self.path.exists():
            raise EngineeringError(f'Schematic already exists: {path}')
        self.tree = (s.node('kicad_sch',s.node('version',20230121),s.node('generator',s.Atom('kicad_engineering')),
                           s.node('uuid',uid()),s.node('paper','A4'),s.node('lib_symbols'),
                           s.node('sheet_instances',s.node('path','/',s.node('page','1')))) if create else s.load(self.path))
        if self.tree[0] != 'kicad_sch':
            raise EngineeringError('Not a KiCad schematic')

    @property
    def uuid(self) -> str:
        return str(s.value(self.tree,'uuid'))

    def symbols(self) -> list[list]:
        return s.children(self.tree,'symbol')

    @staticmethod
    def props(obj: list) -> dict:
        return {x[1]:x[2] for x in s.children(obj,'property')}

    def find(self, reference: str, unit: int | None = None) -> list:
        matches = [x for x in self.symbols() if self.props(x).get('Reference') == reference and
                   (unit is None or int(s.value(x,'unit',1)) == unit)]
        if len(matches) != 1:
            raise EngineeringError(f'Expected one symbol for {reference}; found {len(matches)}. Specify unit for multi-unit components.')
        return matches[0]

    def place(self, lib_id: str, reference: str, value: str | None = None,
              x: float = 100, y: float = 100, angle: float = 0,
              footprint: str | None = None, unit: int = 1, properties: dict | None = None) -> str:
        if any(self.props(o).get('Reference') == reference and int(s.value(o,'unit',1)) == unit for o in self.symbols()):
            raise EngineeringError(f'Duplicate reference/unit: {reference}/{unit}')
        library = s.child(self.tree,'lib_symbols')
        definition = next((a for a in s.children(library,'symbol') if a[1] == lib_id),None)
        if definition is None:
            definition = get_symbol(lib_id,self.path.parent)
            definition[1] = lib_id
            library.append(definition)
        props = self.props(definition)
        props.update({'Reference':reference,'Value':value if value is not None else props.get('Value',lib_id.split(':')[1])})
        if footprint is not None:
            props['Footprint'] = footprint
        props.update(properties or {})
        ident = uid()
        obj = s.node('symbol',s.node('lib_id',lib_id),s.node('at',x,y,angle),s.node('unit',unit),
                     s.node('in_bom',s.Atom('yes')),s.node('on_board',s.Atom('yes')),s.node('dnp',s.Atom('no')),s.node('uuid',ident))
        for i,(key,val) in enumerate(props.items()):
            obj.append(s.node('property',key,str(val),s.node('at',x+3,y-3+i*2.54 if i<2 else y,0),effects(hide=i>=2)))
        for part in s.children(definition,'symbol'):
            for pin in s.children(part,'pin'):
                obj.append(s.node('pin',str(s.value(pin,'number')),s.node('uuid',uid())))
        obj.append(s.node('instances',s.node('project',self.path.stem,
                    s.node('path','/'+self.uuid,s.node('reference',reference),s.node('unit',unit)))))
        self.tree.append(obj)
        return ident

    def property(self, reference: str, name: str, value: str, unit: int | None = None) -> None:
        obj = self.find(reference,unit)
        prop = next((x for x in s.children(obj,'property') if x[1] == name),None)
        if prop:
            prop[2] = value
        else:
            at = s.child(obj,'at')
            obj.append(s.node('property',name,value,s.node('at',at[1],at[2],0),effects(hide=True)))
        if name == 'Reference':
            for n in s.walk(obj):
                if n[0] == 'reference':
                    n[1] = value

    def transform(self, reference: str, x: float | None = None, y: float | None = None,
                  angle: float | None = None, mirror: str | None = None, unit: int | None = None) -> None:
        obj = self.find(reference,unit)
        at = s.child(obj,'at')
        oldx,oldy = float(at[1]),float(at[2])
        nx,ny = oldx if x is None else x,oldy if y is None else y
        at[1:3] = [nx,ny]
        if angle is not None:
            at[3] = angle
        for prop in s.children(obj,'property'):
            p = s.child(prop,'at')
            p[1],p[2] = float(p[1])+nx-oldx,float(p[2])+ny-oldy
        if mirror:
            if mirror not in {'x','y'}:
                raise EngineeringError('Mirror must be x or y')
            s.set_child(obj,'mirror',s.Atom(mirror))

    def duplicate(self, reference: str, new_reference: str, dx: float, dy: float) -> str:
        if any(self.props(x).get('Reference') == new_reference for x in self.symbols()):
            raise EngineeringError('Duplicate reference')
        obj = copy.deepcopy(self.find(reference))
        for n in s.walk(obj):
            if n[0] == 'uuid':
                n[1] = uid()
        self.tree.append(obj)
        # Change this specific object before lookup so old reference is unambiguous.
        next(x for x in s.children(obj,'property') if x[1]=='Reference')[2] = new_reference
        for n in s.walk(obj):
            if n[0]=='reference': n[1]=new_reference
        at = s.child(obj,'at')
        self.transform(new_reference,float(at[1])+dx,float(at[2])+dy)
        return str(s.value(obj,'uuid'))

    def pins(self, reference: str, unit: int | None = None) -> list[dict]:
        obj = self.find(reference,unit)
        definition = next(x for x in s.children(s.child(self.tree,'lib_symbols'),'symbol') if x[1] == s.value(obj,'lib_id'))
        at = s.child(obj,'at'); x,y,a = map(float,at[1:4]); theta=math.radians(a)
        u = int(s.value(obj,'unit',1)); mirror = s.value(obj,'mirror')
        pins=[]
        for part in s.children(definition,'symbol'):
            if int(str(part[1]).rsplit('_',2)[-2]) not in (0,u):
                continue
            for p in s.children(part,'pin'):
                pa=s.child(p,'at'); px,py=map(float,pa[1:3])
                if mirror=='x': py=-py
                if mirror=='y': px=-px
                rx=px*math.cos(theta)-py*math.sin(theta)
                ry=px*math.sin(theta)+py*math.cos(theta)
                pins.append({'number':str(s.value(p,'number')),'name':str(s.value(p,'name')),
                             'electrical_type':str(p[1]),'x':round(x+rx,6),'y':round(y-ry,6)})
        return pins

    def wire(self, points: list[list[float]], bus: bool = False) -> list[str]:
        ids=[]; tag='bus' if bus else 'wire'
        for a,b in zip(points,points[1:]):
            if a == b:
                raise EngineeringError('Zero-length wire')
            key={tuple(map(float,a)),tuple(map(float,b))}
            exists=next((o for o in s.children(self.tree,tag) if {tuple(map(float,n[1:3])) for n in s.children(s.child(o,'pts'),'xy')} == key),None)
            if exists:
                ids.append(str(s.value(exists,'uuid'))); continue
            ident=uid()
            self.tree.append(s.node(tag,s.node('pts',s.node('xy',*a),s.node('xy',*b)),
                             s.node('stroke',s.node('width',0),s.node('type',s.Atom('default'))),s.node('uuid',ident)))
            ids.append(ident)
        return ids

    def marker(self, kind: str, x: float, y: float, text: str = '', angle: float = 0) -> str:
        allowed={'junction','no_connect','label','global_label','hierarchical_label','text'}
        if kind not in allowed:
            raise EngineeringError(f'Marker kind must be one of {allowed}')
        ident=uid(); obj=s.node(kind)
        if kind in {'label','global_label','hierarchical_label','text'}: obj.append(text)
        obj.append(s.node('at',x,y,*([angle] if kind not in {'junction','no_connect'} else [])))
        if kind=='junction': obj.extend([s.node('diameter',0),s.node('color',0,0,0,0)])
        if kind in {'global_label','hierarchical_label'}: obj.append(s.node('shape',s.Atom('input')))
        if kind in {'label','global_label','hierarchical_label','text'}: obj.append(effects())
        obj.append(s.node('uuid',ident));self.tree.append(obj);return ident

    def add_sheet(self, name: str, filename: str, x: float, y: float, pins: list[dict] = ()) -> str:
        if Path(filename).is_absolute() or '..' in Path(filename).parts:
            raise EngineeringError('Hierarchical sheet file must stay inside project')
        ident=uid()
        obj=s.node('sheet',s.node('at',x,y),s.node('size',30,20),s.node('stroke',s.node('width',0.1524),s.node('type',s.Atom('default'))),
                   s.node('fill',s.node('color',0,0,0,0)),s.node('uuid',ident),
                   s.node('property','Sheetname',name,s.node('at',x,y-1,0),effects()),
                   s.node('property','Sheetfile',filename,s.node('at',x,y+21,0),effects()))
        for i,p in enumerate(pins):
            obj.append(s.node('pin',p['name'],s.Atom(p.get('type','input')),s.node('at',x,y+2.54*(i+1),180),effects(),s.node('uuid',uid())))
        obj.append(s.node('instances',s.node('project',self.path.stem,s.node('path','/'+self.uuid,s.node('page',str(len(s.children(self.tree,'sheet'))+2))))))
        self.tree.append(obj);return ident

    def delete(self, ident: str) -> None:
        found=[x for x in self.tree if isinstance(x,list) and s.value(x,'uuid')==ident]
        if len(found)!=1: raise EngineeringError(f'UUID not found: {ident}')
        self.tree.remove(found[0])

    def page(self,size: str='A4',title: str='',revision: str='',company: str='') -> None:
        if size not in {'A0','A1','A2','A3','A4','A5','A','B','C','D','E','USLetter','USLegal','USLedger'}:raise EngineeringError('Unsupported paper size')
        s.set_child(self.tree,'paper',size)
        block=s.child(self.tree,'title_block')
        if block is None:block=s.node('title_block');self.tree.append(block)
        for key,val in [('title',title),('rev',revision),('company',company)]:
            if val:s.set_child(block,key,val)

    def bus_entry(self,x: float,y: float,dx: float=2.54,dy: float=2.54) -> str:
        ident=uid();self.tree.append(s.node('bus_entry',s.node('at',x,y),s.node('size',dx,dy),
            s.node('stroke',s.node('width',0),s.node('type',s.Atom('default'))),s.node('uuid',ident)));return ident

    def graphic(self,points: list[list[float]],width: float=0.254) -> str:
        if len(points)<2:raise EngineeringError('Graphic needs two points')
        ident=uid();self.tree.append(s.node('polyline',s.node('pts',*[s.node('xy',*p) for p in points]),
            s.node('stroke',s.node('width',width),s.node('type',s.Atom('default'))),s.node('fill',s.node('type',s.Atom('none'))),s.node('uuid',ident)));return ident

    def rename_sheet(self,ident: str,name: str,filename: str | None=None) -> None:
        sheet=next((x for x in s.children(self.tree,'sheet') if s.value(x,'uuid')==ident),None)
        if sheet is None:raise EngineeringError('Sheet UUID missing')
        for prop in s.children(sheet,'property'):
            if prop[1]=='Sheetname':prop[2]=name
            if filename and prop[1]=='Sheetfile':
                if Path(filename).is_absolute() or '..' in Path(filename).parts:raise EngineeringError('Sheet path escapes project')
                prop[2]=filename

    def inspect(self) -> dict:
        refs=[(self.props(x).get('Reference'),str(s.value(x,'unit',1))) for x in self.symbols()]
        return {'path':str(self.path),'uuid':self.uuid,'version':s.value(self.tree,'version'),
                'components':[{'uuid':s.value(x,'uuid'),'lib_id':s.value(x,'lib_id'),'properties':self.props(x),'at':s.child(x,'at')[1:]} for x in self.symbols()],
                'duplicate_reference_units':[list(k) for k,v in Counter(refs).items() if v>1],
                'wire_count':len(s.children(self.tree,'wire')),'sheet_count':len(s.children(self.tree,'sheet'))}

    def save(self) -> Path | None:
        if self.inspect()['duplicate_reference_units']:
            raise EngineeringError('Duplicate references/units')
        backup=atomic_write(self.path,(s.dumps(self.tree)+'\n').encode(),self.original,s.load)
        self.original=digest(self.path)
        return backup
