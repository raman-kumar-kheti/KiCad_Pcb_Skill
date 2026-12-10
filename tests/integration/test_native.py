import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from kicad_engineering.project import create,rename,archive,import_archive
from kicad_engineering.schematic import Schematic
from kicad_engineering.pcb import PCB
from kicad_engineering.validation import netlist,check
from kicad_engineering.errors import EngineeringError,Unsupported
from kicad_engineering import symbols,footprints,libraries,components,sexpr


@unittest.skipUnless(shutil.which('kicad-cli') and importlib.util.find_spec('pcbnew'),'Real KiCad CLI and pcbnew required')
class NativeTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);create(self.root,'test')
    def tearDown(self):self.temp.cleanup()

    def test_project_rename_updates_schematic_instances(self):
        s=Schematic(self.root/'test.kicad_sch');s.place('Device:R','R1');s.save()
        old_uuid=s.uuid;rename(self.root,'test','renamed',True)
        s=Schematic(self.root/'renamed.kicad_sch');self.assertEqual(s.uuid,old_uuid)
        names=[n[1] for n in sexpr.walk(s.tree) if n[0]=='project'];self.assertEqual(names,['renamed'])
        result=netlist(s.path,self.root/'net.xml');self.assertEqual(result['components'][0]['reference'],'R1')

    def test_schematic_transform_preserves_pin_connectivity(self):
        s=Schematic(self.root/'test.kicad_sch');s.place('Device:R','R1','1k',100,100,90)
        pins=s.pins('R1');self.assertAlmostEqual(pins[0]['x'],96.19)
        s.place('Device:R','R2','2k',120,100,90)
        a=s.pins('R1')[1];b=s.pins('R2')[0];s.wire([[a['x'],a['y']],[b['x'],b['y']]])
        s.save();r=netlist(s.path,self.root/'net.xml')
        self.assertTrue(any({(p['ref'],p['pin']) for p in n['nodes']}=={('R1','2'),('R2','1')} for n in r['nets']))

    def test_duplicate_wire_is_idempotent(self):
        s=Schematic(self.root/'test.kicad_sch');a=s.wire([[10,10],[20,10]]);b=s.wire([[20,10],[10,10]])
        self.assertEqual(a,b);self.assertEqual(s.inspect()['wire_count'],1)

    def test_unknown_schematic_fields_survive(self):
        s=Schematic(self.root/'test.kicad_sch');s.tree.append(sexpr.node('future_test',sexpr.Atom('yes')));s.save()
        other=Schematic(s.path);other.place('Device:R','R1');other.save()
        self.assertEqual(sexpr.value(sexpr.load(s.path),'future_test'),'yes')

    def test_custom_component_roundtrip_and_pin_map(self):
        sym={'name':'Header2','reference':'J','source':'Generic educational connector: 2 pins, 2.54 mm pitch',
             'pins':[{'number':'1','name':'A','type':'passive','at':[-5.08,1.27]},{'number':'2','name':'B','type':'passive','at':[-5.08,-1.27]}]}
        fp={'name':'Header2','source':sym['source'],'body_mm':[2.54,5.08],
            'pads':[{'number':str(i+1),'type':'thru_hole','shape':'circle','size':[1.7,1.7],'drill':1.0,'at':[0,i*2.54]} for i in range(2)]}
        symbols.create(self.root/'Demo.kicad_sym',sym);footprints.create(self.root/'Demo.pretty'/'Header2.kicad_mod',fp)
        libraries.register(self.root,'Demo',self.root/'Demo.kicad_sym','symbol');libraries.register(self.root,'Demo',self.root/'Demo.pretty','footprint')
        self.assertTrue(components.match('Demo:Header2','Demo:Header2',self.root)['matches'])
        s=Schematic(self.root/'test.kicad_sch');s.place('Demo:Header2','J1',footprint='Demo:Header2');s.save()
        r=netlist(s.path,self.root/'custom.net');self.assertEqual(r['components'][0]['footprint'],'Demo:Header2')
        b=PCB(self.root/'test.kicad_pcb');b.add_footprint('Demo:Header2','J1',[50,50]);b.save()
        self.assertEqual(len(PCB(b.path).inspect()['footprints'][0]['pads']),2)

    def test_duplicate_pin_numbers_rejected(self):
        with self.assertRaises(EngineeringError):symbols.create(self.root/'X.kicad_sym',{'name':'X','source':'test','pins':[{'number':'1'},{'number':'1'}]})

    def test_native_tracks_vias_and_zones(self):
        b=PCB(self.root/'test.kicad_pcb');b.outline([[10,10],[40,10],[40,40],[10,40]])
        a=b.track('GND',[[15,15],[20,15]],.3);self.assertEqual(a,b.track('GND',[[20,15],[15,15]],.3))
        b.via('GND',[20,15]);b.zone('GND',[[11,11],[39,11],[39,39],[11,39]]);b.fill();b.save()
        r=PCB(b.path).inspect();self.assertEqual(len(r['tracks']),2);self.assertEqual(r['zones'],1)

    def test_invalid_board_outline_fails_actual_drc(self):
        r=check('drc',self.root/'test.kicad_pcb',self.root/'drc.txt')
        self.assertFalse(r['passed']);self.assertIn('invalid_outline',r['by_type'])

    def test_empty_rectangle_passes_actual_drc(self):
        b=PCB(self.root/'test.kicad_pcb');b.outline([[10,10],[40,10],[40,40],[10,40]]);b.save()
        self.assertTrue(check('drc',b.path,self.root/'drc.txt')['passed'])

    def test_archive_import(self):
        archive(self.root,self.root/'project.zip');dest=self.root/'copy';import_archive(self.root/'project.zip',dest)
        self.assertTrue((dest/'test.kicad_pcb').exists())

    def test_cli_machine_readable_failure(self):
        cli=Path(__file__).resolve().parents[2]/'scripts'/'kicadctl.py'
        r=subprocess.run([sys.executable,str(cli),'--project',str(self.root),'pcb','inspect','--file','../outside.kicad_pcb'],text=True,capture_output=True)
        self.assertNotEqual(r.returncode,0);data=json.loads(r.stdout);self.assertFalse(data['success']);self.assertTrue(data['errors'])
