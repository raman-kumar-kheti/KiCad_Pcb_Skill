from __future__ import annotations
import math
import tempfile
from pathlib import Path
from .runtime import pcbnew_module
from .libraries import library_path
from .state import digest,atomic_write,assert_closed
from .errors import EngineeringError


class PCB:
    """Offline native pcbnew adapter. Save refuses open projects; not a live API."""
    def __init__(self,path: Path,create: bool=False):
        self.p=pcbnew_module();self.path=Path(path).resolve();self.original=digest(self.path)
        if create and self.path.exists():raise EngineeringError('Board already exists')
        self.board=self.p.BOARD() if create else self.p.LoadBoard(str(self.path))
        if self.board is None:raise EngineeringError('Unable to load board')
        self.board.SetFileName(str(self.path))

    def point(self,xy: list[float]):
        return self.p.VECTOR2I(*(self.p.FromMM(float(v)) for v in xy))

    def layer(self,name: str) -> int:
        n=self.board.GetLayerID(name)
        if n<0:raise EngineeringError(f'Unknown layer: {name}')
        return n

    def net(self,name: str):
        nets=self.board.GetNetsByName()
        if name in nets:return nets[name]
        n=self.p.NETINFO_ITEM(self.board,name);self.board.Add(n);return n

    def footprint(self,reference: str):
        found=[f for f in self.board.GetFootprints() if f.GetReference()==reference]
        if len(found)!=1:raise EngineeringError(f'Expected one footprint {reference}; found {len(found)}')
        return found[0]

    def add_footprint(self,lib_id: str,reference: str,at: list[float],value: str='',angle: float=0,
                      nets: dict | None=None,path: str | None=None) -> str:
        if any(f.GetReference()==reference for f in self.board.GetFootprints()):raise EngineeringError(f'Footprint exists: {reference}')
        lib,name=lib_id.split(':',1)
        fp=self.p.FootprintLoad(str(library_path(lib,'footprint',self.path.parent)),name)
        if fp is None:raise EngineeringError(f'Footprint load failed: {lib_id}')
        fp.SetFPID(self.p.LIB_ID(lib,name))
        fp.SetReference(reference);fp.SetValue(value);fp.SetPosition(self.point(at));fp.SetOrientationDegrees(angle)
        if path:fp.SetPath(self.p.KIID_PATH(path))
        self.board.Add(fp)
        for pad in fp.Pads():
            if nets and pad.GetNumber() in nets:pad.SetNet(self.net(nets[pad.GetNumber()]))
        return fp.m_Uuid.AsString()

    def move(self,reference: str,at: list[float] | None=None,angle: float | None=None,
             flip: bool=False,locked: bool | None=None) -> str:
        fp=self.footprint(reference)
        if fp.IsLocked() and (at is not None or angle is not None or flip):raise EngineeringError(f'Footprint {reference} is locked')
        if at is not None:fp.SetPosition(self.point(at))
        if angle is not None:fp.SetOrientationDegrees(angle)
        if flip:fp.Flip(fp.GetPosition(),False)
        if locked is not None:fp.SetLocked(locked)
        return fp.m_Uuid.AsString()

    def track(self,net: str,points: list[list[float]],width: float=0.25,layer: str='F.Cu') -> list[str]:
        if width<=0:raise EngineeringError('Track width must be positive mm')
        lay=self.layer(layer)
        if not self.p.IsCopperLayer(lay):raise EngineeringError('Tracks require a copper layer')
        n=self.net(net);ids=[]
        for a,b in zip(points,points[1:]):
            pa,pb=self.point(a),self.point(b)
            if pa==pb:raise EngineeringError('Zero-length track')
            existing=next((t for t in self.board.GetTracks() if not isinstance(t,self.p.PCB_VIA) and t.GetNetCode()==n.GetNetCode() and t.GetLayer()==lay and t.GetWidth()==self.p.FromMM(width) and
                           ((t.GetStart()==pa and t.GetEnd()==pb) or (t.GetStart()==pb and t.GetEnd()==pa))),None)
            if existing:ids.append(existing.m_Uuid.AsString());continue
            t=self.p.PCB_TRACK(self.board);t.SetStart(pa);t.SetEnd(pb);t.SetWidth(self.p.FromMM(width));t.SetLayer(lay);t.SetNetCode(n.GetNetCode());self.board.Add(t);ids.append(t.m_Uuid.AsString())
        return ids

    def via(self,net: str,at: list[float],diameter: float=0.6,drill: float=0.3) -> str:
        if not 0<drill<diameter:raise EngineeringError('Via requires 0 < drill < diameter')
        pt=self.point(at);n=self.net(net)
        for t in self.board.GetTracks():
            if isinstance(t,self.p.PCB_VIA) and t.GetPosition()==pt and t.GetNetCode()==n.GetNetCode():return t.m_Uuid.AsString()
        v=self.p.PCB_VIA(self.board);v.SetPosition(pt);v.SetWidth(self.p.FromMM(diameter));v.SetDrill(self.p.FromMM(drill));v.SetViaType(self.p.VIATYPE_THROUGH);v.SetLayerPair(self.p.F_Cu,self.p.B_Cu);v.SetNetCode(n.GetNetCode());self.board.Add(v);return v.m_Uuid.AsString()

    def outline(self,points: list[list[float]],layer: str='Edge.Cuts',width: float=0.05) -> list[str]:
        if len(points)<3 or abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1])))<1e-8:
            raise EngineeringError('Outline needs a nonzero-area polygon')
        ids=[]
        for a,b in zip(points,points[1:]+points[:1]):
            if a==b:continue
            sh=self.p.PCB_SHAPE(self.board);sh.SetShape(self.p.SHAPE_T_SEGMENT);sh.SetStart(self.point(a));sh.SetEnd(self.point(b));sh.SetLayer(self.layer(layer));sh.SetWidth(self.p.FromMM(width));self.board.Add(sh);ids.append(sh.m_Uuid.AsString())
        return ids

    def zone(self,net: str,points: list[list[float]],layer: str='B.Cu',clearance: float=0.25,
             priority: int=0,keepout: bool=False,thermal_gap: float=0.3,thermal_spoke: float=0.3,
             keepout_footprints: bool=True) -> str:
        if len(points)<3:raise EngineeringError('Zone requires polygon')
        z=self.p.ZONE(self.board);z.SetLayer(self.layer(layer));z.SetNetCode(self.net(net).GetNetCode());z.SetLocalClearance(self.p.FromMM(clearance));z.SetAssignedPriority(priority)
        z.SetThermalReliefGap(self.p.FromMM(thermal_gap));z.SetThermalReliefSpokeWidth(self.p.FromMM(thermal_spoke))
        if keepout:
            z.SetIsRuleArea(True)
            for method in ['SetDoNotAllowTracks','SetDoNotAllowVias','SetDoNotAllowPads','SetDoNotAllowFootprints','SetDoNotAllowCopperPour']:getattr(z,method)(True)
            z.SetDoNotAllowFootprints(keepout_footprints)
        poly=z.Outline();poly.NewOutline()
        for x,y in points:poly.Append(self.p.FromMM(x),self.p.FromMM(y))
        self.board.Add(z);return z.m_Uuid.AsString()

    def fill(self) -> None:
        self.board.BuildConnectivity();self.p.ZONE_FILLER(self.board).Fill(self.board.Zones())

    def text(self,text: str,at: list[float],layer: str='F.SilkS',size: float=1.0,
             angle: float=0.0,bold: bool=False,thickness: float=0.15) -> str:
        t=self.p.PCB_TEXT(self.board);t.SetText(text);t.SetPosition(self.point(at))
        t.SetLayer(self.layer(layer));t.SetTextSize(self.point([size,size]))
        t.SetTextThickness(self.p.FromMM(thickness));t.SetBold(bold)
        if angle:t.SetTextAngleDegrees(angle)
        self.board.Add(t);return t.m_Uuid.AsString()

    def label_footprint_pins(self,reference: str,labels: dict[str,str] | None=None,
                             offset: list[float] | None=None,layer: str='F.SilkS',
                             size: float=0.85,thickness: float=0.15) -> list[str]:
        """Add silkscreen pin labels near a footprint's pads (from explicit map or assigned net names)."""
        fp=self.footprint(reference)
        dx,dy=offset if offset is not None else [2.5,0.0]
        ids=[];seen=set()
        for pad in fp.Pads():
            num=pad.GetNumber()
            if not num or num in seen:continue
            txt=(labels.get(num) if labels is not None else None) or pad.GetNetname()
            if not txt:continue
            txt=txt.lstrip('/')
            seen.add(num)
            pos=pad.GetPosition()
            x,y=self.p.ToMM(pos.x)+float(dx),self.p.ToMM(pos.y)+float(dy)
            ids.append(self.text(txt,[x,y],layer=layer,size=size,thickness=thickness))
        return ids

    def polygon(self,points: list[list[float]],layer: str='F.SilkS',width: float=0.1,filled: bool=True) -> str:
        if len(points)<3:raise EngineeringError('Polygon requires at least 3 points')
        sh=self.p.PCB_SHAPE(self.board);sh.SetShape(self.p.SHAPE_T_POLY)
        sh.SetLayer(self.layer(layer));sh.SetWidth(self.p.FromMM(width));sh.SetFilled(filled)
        poly=sh.GetPolyShape();poly.NewOutline()
        for x,y in points:poly.Append(self.p.FromMM(x),self.p.FromMM(y))
        self.board.Add(sh);return sh.m_Uuid.AsString()

    def logo_from_image(self,image_path: Path,at: list[float],width_mm: float=12.0,
                        layer: str='F.SilkS',threshold: int=128,invert: bool=False) -> list[str]:
        """Render a monochrome/grayscale image onto PCB silkscreen or copper as vector runs."""
        from PIL import Image
        img_p=Path(image_path)
        if not img_p.is_file():raise EngineeringError(f'Logo image not found: {img_p}')
        if width_mm<=0:raise EngineeringError('Logo width_mm must be positive')
        lay=self.layer(layer)
        with Image.open(img_p) as im:
            gray=im.convert('L')
            # Limit resolution to keep KiCad file size compact and crisp on silkscreen.
            max_cols=min(120,max(16,int(round(width_mm/0.15))))
            aspect=gray.height/max(1,gray.width)
            cols=max_cols;rows=max(1,int(round(cols*aspect)))
            small=gray.resize((cols,rows),Image.Resampling.BILINEAR)
            px_w=width_mm/cols;ox,oy=at[0]-width_mm/2.0,at[1]-(rows*px_w)/2.0
            ids=[]
            for r in range(rows):
                c=0
                while c<cols:
                    val=small.getpixel((c,r))
                    on=(val>=threshold) if invert else (val<threshold)
                    if not on:c+=1;continue
                    c0=c
                    while c<cols and ((small.getpixel((c,r))>=threshold) if invert else (small.getpixel((c,r))<threshold)):
                        c+=1
                    x0=ox+c0*px_w;x1=ox+c*px_w;y0=oy+r*px_w;y1=y0+px_w
                    ids.append(self.polygon([[x0,y0],[x1,y0],[x1,y1],[x0,y1]],layer=layer,width=0.01,filled=True))
            return ids

    def configure(self,layers: int=2,thickness: float=1.6,min_clearance: float=0.2,min_track: float=0.2) -> None:
        if layers not in range(2,33,2) or min(thickness,min_clearance,min_track)<=0:raise EngineeringError('Invalid board configuration')
        self.board.SetCopperLayerCount(layers)
        ds=self.board.GetDesignSettings();ds.SetBoardThickness(self.p.FromMM(thickness));ds.m_MinClearance=self.p.FromMM(min_clearance);ds.m_TrackMinWidth=self.p.FromMM(min_track)

    def remove(self,ident: str) -> None:
        for obj in [*self.board.GetTracks(),*self.board.GetFootprints(),*self.board.Drawings(),*self.board.Zones()]:
            if obj.m_Uuid.AsString()==ident:self.board.Remove(obj);obj.thisown=True;return
        raise EngineeringError(f'Object not found: {ident}')

    def inspect(self) -> dict:
        self.board.BuildConnectivity()
        def xy(p):return [self.p.ToMM(p.x),self.p.ToMM(p.y)]
        tracks=[{'uuid':t.m_Uuid.AsString(),'net':t.GetNetname(),'layer':self.board.GetLayerName(t.GetLayer()),'start':xy(t.GetStart()),'end':xy(t.GetEnd()),'width':self.p.ToMM(t.GetWidth()),'length':self.p.ToMM(t.GetLength()) if not isinstance(t,self.p.PCB_VIA) else 0,'via':isinstance(t,self.p.PCB_VIA)} for t in self.board.GetTracks()]
        return {'path':str(self.path),'footprints':[{'uuid':f.m_Uuid.AsString(),'reference':f.GetReference(),'value':f.GetValue(),'footprint':f.GetFPIDAsString(),'at':xy(f.GetPosition()),'angle':f.GetOrientationDegrees(),'locked':f.IsLocked(),'pads':[{'number':p.GetNumber(),'net':p.GetNetname(),'at':xy(p.GetPosition())} for p in f.Pads()]} for f in self.board.GetFootprints()],
                'tracks':tracks,'zones':len(list(self.board.Zones())),'copper_layers':self.board.GetCopperLayerCount(),
                'unconnected_count':self.board.GetConnectivity().GetUnconnectedCount(False),
                'net_track_lengths_mm':{n:sum(t['length'] for t in tracks if t['net']==n) for n in {t['net'] for t in tracks}}}

    def save(self) -> Path | None:
        assert_closed(self.path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='kicad-save-') as td:
            temp=Path(td)/self.path.name
            if not self.p.SaveBoard(str(temp),self.board,True):raise EngineeringError('Native board serialization failed')
            def validate(p):
                if self.p.LoadBoard(str(p)) is None:raise EngineeringError('Native board readback failed')
            backup=atomic_write(self.path,temp.read_bytes(),self.original,validate)
        self.original=digest(self.path);return backup

    def apply(self,operations: list[dict],allow_remove: bool=False) -> list:
        results=[]
        allowed={'add_footprint','move','track','via','outline','zone','fill','text','label_footprint_pins','polygon','logo_from_image','configure','remove'}
        for op in operations:
            args=dict(op);name=args.pop('op')
            if name not in allowed:raise EngineeringError(f'Unknown PCB operation: {name}')
            if name=='remove' and not allow_remove:raise EngineeringError('Removal requires destructive authorization')
            results.append(getattr(self,name)(**args))
        return results
