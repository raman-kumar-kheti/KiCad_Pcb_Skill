#!/usr/bin/env python3
"""Reproducible engineering examples using installed official KiCad libraries."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from kicad_engineering.project import create
from kicad_engineering.schematic import Schematic
from kicad_engineering.pcb import PCB
from kicad_engineering.validation import netlist,check,compare_netlist
from kicad_engineering.routing import synchronize_new_board,route_between,export_dsn
from kicad_engineering.export import manufacturing,export

R='Resistor_SMD:R_0805_2012Metric'
C='Capacitor_SMD:C_0805_2012Metric'
J2='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical'
J6='Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical'


def connect_labels(s: Schematic,connections: dict) -> None:
    # KiCad's electrical connection grid is 50 mil (1.27 mm).
    for obj in s.symbols():
        ref=s.props(obj)['Reference'];at=__import__('kicad_engineering.sexpr',fromlist=['child']).child(obj,'at')
        s.transform(ref,round(float(at[1])/1.27)*1.27,round(float(at[2])/1.27)*1.27)
    for ref in [s.props(x)['Reference'] for x in s.symbols()]:
        for pin in s.pins(ref):
            key=f'{ref}.{pin["number"]}'
            if key in connections:
                x,y=pin['x'],pin['y'];end=[x-5.08,y]
                s.wire([[x,y],end]);s.marker('label',*end,text=connections[key])
            else:s.marker('no_connect',pin['x'],pin['y'])


def finish(root: Path,name: str,placements: dict,outline: list) -> tuple[PCB,dict]:
    sch=root/(name+'.kicad_sch');pcb=root/(name+'.kicad_pcb')
    net=netlist(sch,root/'artifacts'/'netlist.xml')
    (root/'artifacts'/'netlist.json').write_text(json.dumps(net,indent=2))
    b=PCB(pcb);synchronize_new_board(b,net,placements);b.outline(outline)
    return b,net


def led(root: Path) -> dict:
    name='led';create(root,name);s=Schematic(root/(name+'.kicad_sch'))
    s.place('Connector_Generic:Conn_01x02','J1','5V INPUT',70,85,footprint=J2)
    s.place('Device:R','R1','1k',100,85,footprint=R)
    s.place('Device:LED','D1','LED',130,85,footprint='LED_SMD:LED_0805_2012Metric')
    connect_labels(s,{'J1.1':'VCC','J1.2':'GND','R1.1':'VCC','R1.2':'LED_A','D1.2':'LED_A','D1.1':'GND'})
    s.marker('text',95,110,text='Educational LED circuit: external 5 V supply; 1 kohm limits current. Verify selected LED ratings.')
    s.save()
    b,net=finish(root,name,{'J1':{'at':[55,55]},'R1':{'at':[65,55]},'D1':{'at':[75,55]}},[[50,48],[82,48],[82,65],[50,65]])
    route_between(b,('J1','1'),('R1','1'),width=0.4)
    route_between(b,('R1','2'),('D1','2'),[[68,55],[68,51],[78,51],[78,55]],width=0.3)
    route_between(b,('D1','1'),('J1','2'),[[73,55],[73,61],[55,61]],width=0.4)
    b.save();info=b.inspect();parity=compare_netlist(info,net)
    drc=check('drc',b.path,root/'artifacts'/'drc.txt')
    exports=manufacturing(b.path,root/'manufacturing',s.path)
    export(s.path,'svg',root/'artifacts'/'schematic-svg')
    export(b.path,'svg',root/'artifacts'/'board.svg',layers='F.Cu,F.SilkS,Edge.Cuts')
    report={'example':'LED','parity':parity,'drc':drc,'unconnected':info['unconnected_count'],'manufacturing':exports['manifest']}
    (root/'verification.json').write_text(json.dumps(report,indent=2));return report


def regulator(root: Path) -> dict:
    name='regulator';create(root,name);s=Schematic(root/(name+'.kicad_sch'))
    specs=[('Connector_Generic:Conn_01x02','J1','5V INPUT',60,70,J2),('Regulator_Linear:LM1117MP-3.3','U1','LM1117MP-3.3',100,70,'Package_TO_SOT_SMD:SOT-223-3_TabPin2'),
           ('Device:C_Polarized','C1','10u input',80,100,'Capacitor_SMD:CP_Elec_5x5.8'),('Device:C_Polarized','C2','10u tantalum; ESR 0.3-22 ohm',120,100,'Capacitor_Tantalum_SMD:CP_EIA-3216-18_Kemet-A'),
           ('Connector_Generic:Conn_01x02','J2','3V3 OUTPUT',150,70,J2)]
    for lib,ref,val,x,y,fp in specs:s.place(lib,ref,val,x,y,footprint=fp)
    connect_labels(s,{'J1.1':'VIN','J1.2':'GND','U1.1':'GND','U1.2':'VOUT','U1.3':'VIN','C1.1':'VIN','C1.2':'GND','C2.1':'VOUT','C2.2':'GND','J2.1':'VOUT','J2.2':'GND'})
    s.save();b,net=finish(root,name,{'J1':{'at':[55,60]},'U1':{'at':[70,60]},'C1':{'at':[60,68]},'C2':{'at':[78,68]},'J2':{'at':[85,60]}},[[50,50],[92,50],[92,78],[50,78]])
    b.save();export_dsn(b.path,root/'artifacts'/'regulator.dsn')
    report={'example':'regulator','status':'placed, unrouted engineering demonstration','parity':compare_netlist(b.inspect(),net),
            'drc':check('drc',b.path,root/'artifacts'/'drc.txt')}
    manufacturing(b.path,root/'manufacturing',s.path)
    (root/'verification.json').write_text(json.dumps(report,indent=2));return report


def esp32(root: Path) -> dict:
    name='esp32';create(root,name);s=Schematic(root/(name+'.kicad_sch'))
    from kicad_engineering import sexpr as sx
    from kicad_engineering.libraries import library_path,register
    # Preserve published pad positions; omit optional baseboard thermal vias
    # that require 0.2 mm drilling, and omit silkscreen outside this board edge.
    original=library_path('RF_Module','footprint')/'ESP32-WROOM-32D.kicad_mod'
    fp=sx.load(original);fp[1]='ESP32-WROOM-32E_NoThermalVias'
    fp[:]=[n for n in fp if not (isinstance(n,list) and n and n[0]=='pad' and n[2]=='thru_hole')]
    fp[:]=[n for n in fp if not (isinstance(n,list) and n and n[0]=='fp_line' and sx.value(n,'layer')=='F.SilkS' and
             min(float(sx.child(n,'start')[2]),float(sx.child(n,'end')[2])) < -9.7)]
    lib=root/'Demo.pretty';lib.mkdir();(lib/'ESP32-WROOM-32E_NoThermalVias.kicad_mod').write_text(sx.dumps(fp)+'\n')
    register(root,'Demo',lib,'footprint')
    (root/'footprint-provenance.json').write_text(json.dumps({'source':str(original),'upstream':'https://gitlab.com/kicad/libraries/kicad-footprints',
        'license':'CC-BY-SA-4.0 with KiCad library exception','changes':['Removed optional 0.2 mm thermal through-hole pads; retained all SMD pad 39 geometry','Removed silkscreen outside carrier edge'],
        'package_dimensions':'Unchanged from installed official library; ESP32-WROOM-32E symbol assigns the 32D land pattern'},indent=2))
    specs=[('RF_Module:ESP32-WROOM-32E','U1','ESP32-WROOM-32E',100,95,'Demo:ESP32-WROOM-32E_NoThermalVias'),
           ('Connector_Generic:Conn_01x06','J1','3V3 UART PROGRAMMER',45,85,J6),
           ('Device:R','R1','10k EN pullup',160,60,R),('Device:R','R2','10k BOOT pullup',185,60,R),
           ('Device:C','C1','1u EN delay',160,90,C),('Device:C','C2','100n decoupling',185,90,C),
           ('Device:C','C3','10u bulk',210,90,C),('Connector_Generic:Conn_01x02','J2','BOOT jumper',160,120,J2),
           ('Connector_Generic:Conn_01x02','J3','RESET jumper',185,120,J2)]
    for lib,ref,val,x,y,fp in specs:s.place(lib,ref,val,x,y,footprint=fp)
    conn={'U1.1':'GND','U1.15':'GND','U1.38':'GND','U1.39':'GND','U1.2':'3V3','U1.3':'EN','U1.25':'BOOT',
          'U1.34':'UART_RX','U1.35':'UART_TX','J1.1':'3V3','J1.2':'GND','J1.3':'UART_TX','J1.4':'UART_RX','J1.5':'EN','J1.6':'BOOT',
          'R1.1':'3V3','R1.2':'EN','R2.1':'3V3','R2.2':'BOOT','C1.1':'EN','C1.2':'GND','C2.1':'3V3','C2.2':'GND',
          'C3.1':'3V3','C3.2':'GND','J2.1':'BOOT','J2.2':'GND','J3.1':'EN','J3.2':'GND'}
    connect_labels(s,conn);s.save()
    placements={'U1':{'at':[80,65]},'J1':{'at':[55,85]},'R1':{'at':[65,73]},'R2':{'at':[95,75]},
                'C1':{'at':[65,78]},'C2':{'at':[65,68]},'C3':{'at':[60,68]},'J2':{'at':[96,95]},'J3':{'at':[65,95]}}
    b,net=finish(root,name,placements,[[50,55],[105,55],[105,110],[50,110]])
    # The module antenna extends beyond the upper board edge. A conservative extra
    # keepout on BOTH copper layers remains explicit and is reviewed by native DRC.
    for layer in ['F.Cu','B.Cu']:b.zone('GND',[[65,40],[95,40],[95,54.5],[65,54.5]],layer=layer,keepout=True,keepout_footprints=False)
    route_between(b,('R1','2'),('C1','1'),[[67,73],[67,75.5],[63,75.5],[63,78]],width=0.25)
    b.save();export_dsn(b.path,root/'artifacts'/'esp32.dsn')
    report={'example':'ESP32','status':'partially routed engineering demonstration; NOT production certified',
            'parity':compare_netlist(b.inspect(),net),'drc':check('drc',b.path,root/'artifacts'/'drc.txt'),
            'unconnected':b.inspect()['unconnected_count'],'supply':'external regulated 3.3 V, >=500 mA; UART 3.3 V logic',
            'sources':['https://documentation.espressif.com/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf',
                       'https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html',
                       'https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html']}
    manufacturing(b.path,root/'manufacturing',s.path)
    export(s.path,'svg',root/'artifacts'/'schematic-svg')
    (root/'verification.json').write_text(json.dumps(report,indent=2));return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('example',choices=['led','regulator','esp32']);p.add_argument('output',type=Path);a=p.parse_args()
    print(json.dumps(globals()[a.example](a.output.resolve()),indent=2))
