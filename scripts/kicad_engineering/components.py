from __future__ import annotations
from pathlib import Path
from .libraries import get_symbol,library_path
from . import sexpr as s
from .footprints import inspect


def match(symbol_id: str, footprint_id: str, project: Path | None = None) -> dict:
    sym=get_symbol(symbol_id,project)
    pins={str(s.value(n,'number')) for n in s.walk(sym) if n and n[0]=='pin'}
    lib,name=footprint_id.split(':',1)
    fp=inspect(library_path(lib,'footprint',project)/(name+'.kicad_mod'))
    pads={str(p['number']) for p in fp['pads'] if p['number']}
    return {'symbol':symbol_id,'footprint':footprint_id,'matches':pins==pads,
            'pins_without_pads':sorted(pins-pads),'pads_without_pins':sorted(pads-pins),
            'pins':sorted(pins),'pads':sorted(pads)}
