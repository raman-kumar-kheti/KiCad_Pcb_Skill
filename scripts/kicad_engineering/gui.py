from __future__ import annotations
import os
import re
import time
import fcntl
import hashlib
from contextlib import contextmanager
from .runtime import run
from .errors import Unsupported,EngineeringError


@contextmanager
def desktop_lock():
    """Serialize complete GUI workflows across projects sharing one desktop."""
    key=hashlib.sha256(os.getenv('DISPLAY','wayland').encode()).hexdigest()[:16]
    with open(f'/tmp/kicad-engineering-gui-{os.getuid()}-{key}.lock','a') as stream:
        try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as e:raise EngineeringError('Another engineering GUI workflow owns this desktop') from e
        try:yield
        finally:fcntl.flock(stream,fcntl.LOCK_UN)


class X11:
    def __init__(self):
        if not os.getenv('DISPLAY'):raise Unsupported('No X11 display. On Wayland use AT-SPI or an authorized portal; no security bypass.')
        try:run(['xdotool','getdisplaygeometry'])
        except EngineeringError as e:raise Unsupported('X11/XWayland display is not reachable from this process') from e

    def windows(self) -> list[dict]:
        r=run(['xdotool','search','--onlyvisible','--class','kicad|pcbnew|eeschema|gerbview'],allowed=(0,1))
        windows=[]
        for ident in r['stdout'].split():
            try:windows.append(self.inspect(ident))
            except EngineeringError:continue
        return windows

    def inspect(self,ident: str) -> dict:
        ident=str(int(str(ident),0)) if str(ident).startswith('0x') else str(int(ident))
        klass=run(['xprop','-id',ident,'WM_CLASS'])['stdout']
        if not any(k in klass.lower() for k in ['kicad','pcbnew','eeschema']):raise EngineeringError('Target window is not identified as KiCad')
        title=run(['xdotool','getwindowname',ident])['stdout'].strip()
        geom=run(['xdotool','getwindowgeometry','--shell',ident])['stdout']
        values={k:int(v) for k,v in (line.split('=',1) for line in geom.splitlines() if '=' in line)}
        pid=run(['xdotool','getwindowpid',ident],allowed=(0,1))['stdout'].strip()
        return {'id':ident,'title':title,'class':klass.strip(),'pid':int(pid) if pid.isdigit() else None,
                'geometry':{k.lower():values[k] for k in ['X','Y','WIDTH','HEIGHT'] if k in values}}

    def active(self) -> dict:
        return self.inspect(run(['xdotool','getactivewindow'])['stdout'].strip())

    def activate(self,ident: str) -> dict:
        before=self.inspect(ident)
        run(['xdotool','windowactivate','--sync',str(ident)],allowed=(0,1))
        deadline=time.monotonic()+1.2
        while time.monotonic()<deadline:
            try:
                if self.active()['id']==before['id']:return before
            except EngineeringError:
                pass
            time.sleep(0.1)
        raise EngineeringError('Window activation failed')

    def key(self,ident: str,keys: str) -> dict:
        before=self.activate(ident);run(['xdotool','key','--clearmodifiers',keys]);time.sleep(0.15)
        return {'before':before,'after':self.windows(),'semantic_verification_required':True}

    def type(self,ident: str,text: str) -> dict:
        before=self.activate(ident);run(['xdotool','type','--clearmodifiers','--',text]);return {'before':before,'after':self.windows(),'semantic_verification_required':True}

    def click(self,ident: str,x: int,y: int,button: int=1) -> dict:
        before=self.activate(ident);g=before['geometry']
        if not 0<=x<g['width'] or not 0<=y<g['height']:raise EngineeringError('Click is outside current window geometry')
        if button not in (1,2,3,4,5):raise EngineeringError('Unsupported mouse button')
        run(['xdotool','mousemove','--window',str(ident),str(x),str(y),'click',str(button)])
        return {'before':before,'after':self.windows(),'semantic_verification_required':True}

    def manage(self,ident: str,action: str) -> dict:
        self.inspect(ident)
        if action=='minimize':run(['xdotool','windowminimize',str(ident)])
        elif action in {'maximize','restore'}:
            run(['wmctrl','-ir',hex(int(ident)),'-b',('add' if action=='maximize' else 'remove')+',maximized_vert,maximized_horz'])
        elif action=='activate':self.activate(ident)
        else:raise EngineeringError('Window action must be activate/minimize/maximize/restore')
        return {'action':action,'windows':self.windows()}


class Accessibility:
    """Optional AT-SPI semantics; only operate controls found in a current tree."""
    def __init__(self):
        try:
            import gi
            gi.require_version('Atspi','2.0')
            from gi.repository import Atspi
        except (ImportError,ValueError) as e:raise Unsupported('AT-SPI requires python3-gi and gir1.2-atspi-2.0; GTK/wx control exposure varies') from e
        self.api=Atspi

    def nodes(self) -> list[tuple[list[int],object]]:
        desktop=self.api.get_desktop(0);out=[]
        def visit(obj,path,depth):
            if obj is None or depth>20 or len(out)>5000:return
            try:
                obj.get_name();count=obj.get_child_count();out.append((path,obj))
                for i in range(count):visit(obj.get_child_at_index(i),path+[i],depth+1)
            except Exception as e:
                if type(e).__module__.startswith('gi.') or type(e).__name__=='Error':return
                raise
        for i in range(desktop.get_child_count()):
            app=desktop.get_child_at_index(i)
            if any(k in (app.get_name() or '').lower() for k in ['kicad','pcbnew','eeschema']):visit(app,[i],0)
        return out

    def tree(self) -> list[dict]:
        return [{'path':p,'name':n.get_name(),'role':n.get_role_name()} for p,n in self.nodes()]

    def act(self,path: list[int],expected_name: str,action: str='click',text: str | None=None) -> dict:
        obj=next((n for p,n in self.nodes() if p==path),None)
        if obj is None or obj.get_name()!=expected_name:raise EngineeringError('Accessible control changed; inspect again')
        if text is not None:
            if not obj.get_editable_text_iface().set_text_contents(text):raise EngineeringError('Text entry failed')
        else:
            iface=obj.get_action_iface();index=next((i for i in range(iface.get_n_actions()) if iface.get_action_name(i)==action),None)
            if index is None or not iface.do_action(index):raise EngineeringError('Accessible action unavailable or failed')
        return {'after':self.tree(),'semantic_verification_required':True}

    def named_action(self,frame: str,name: str,action: str='click') -> dict:
        nodes=self.nodes();frames=[p for p,n in nodes if n.get_name()==frame and n.get_role_name() in {'frame','dialog'}]
        matches=[(p,n) for p,n in nodes if n.get_name()==name and any(p[:len(f)]==f for f in frames)]
        if len(matches)!=1:raise EngineeringError(f'Expected one accessible control {name!r} in {frame!r}; found {len(matches)}')
        return self.act(matches[0][0],name,action)
