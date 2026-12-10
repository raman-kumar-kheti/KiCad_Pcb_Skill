import json
import tempfile
import unittest
from pathlib import Path
from kicad_engineering import sexpr as s
from kicad_engineering.state import atomic_write,digest,boundary,project_lock
from kicad_engineering.errors import EngineeringError,Conflict
from kicad_engineering.recovery import checkpoint,restore
from kicad_engineering.validation import parse_drc,compare_netlist
from kicad_engineering.simulation import parse_ascii_raw


class CoreTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def test_parser_preserves_unknown_fields_atoms_and_escaping(self):
        tree=s.parse('(root (unknown "a\\\"b\\\\c\\n" +1.230e-4) (uuid "abc") ;inside\n (future yes))')
        self.assertEqual(tree,s.parse(s.dumps(tree)))
        self.assertIsInstance(s.value(tree,'future'),s.Atom)
        self.assertEqual(s.value(tree,'uuid'),'abc')

    def test_parser_rejects_malformed(self):
        for text in ['(a','a)', '(a) (b)', '(a "unterminated)', '(a))']:
            with self.subTest(text=text),self.assertRaises(EngineeringError):s.parse(text)

    def test_path_traversal_and_symlink_rejected(self):
        with self.assertRaises(EngineeringError):boundary(self.root,'../outside')
        (self.root/'escape').symlink_to('/tmp')
        with self.assertRaises(EngineeringError):boundary(self.root,'escape/outside')

    def test_atomic_write_retains_backup(self):
        p=self.root/'file';p.write_text('old');backup=atomic_write(p,b'new',digest(p))
        self.assertEqual(p.read_text(),'new');self.assertEqual(backup.read_text(),'old')

    def test_external_edit_conflict(self):
        p=self.root/'file';p.write_text('old');sha=digest(p);p.write_text('external')
        with self.assertRaises(Conflict):atomic_write(p,b'new',sha)
        self.assertEqual(p.read_text(),'external')

    def test_failed_validation_does_not_overwrite(self):
        p=self.root/'file';p.write_text('(old)')
        with self.assertRaises(EngineeringError):atomic_write(p,b'(broken',digest(p),s.load)
        self.assertEqual(p.read_text(),'(old)')

    def test_kicad_lock_blocks_mutation(self):
        (self.root/'~board.kicad_pcb.lck').write_text('active')
        with self.assertRaises(Conflict):atomic_write(self.root/'file',b'new',None)

    def test_project_operation_lock(self):
        with project_lock(self.root):
            with self.assertRaises(Conflict):
                with project_lock(self.root):pass

    def test_checkpoint_restore_and_corruption(self):
        p=self.root/'file';p.write_text('original');cp=checkpoint(self.root);p.write_text('changed')
        restore(self.root,cp['id'],True);self.assertEqual(p.read_text(),'original')
        (Path(cp['path'])/'file').write_text('corrupted')
        with self.assertRaises(EngineeringError):restore(self.root,cp['id'],True)

    def test_restore_requires_authorization(self):
        with self.assertRaises(EngineeringError):restore(self.root,'missing')

    def test_drc_fails_on_unconnected_even_without_clearance_errors(self):
        report='** Found 0 DRC violations **\n** Found 1 unconnected pads **\n[unconnected_items]: Missing connection\n Severity: error\n @(1.0 mm, 2.0 mm): Pad\n** Found 0 Footprint errors **'
        r=parse_drc(report);self.assertFalse(r['passed']);self.assertEqual(len(r['violations']),1)

    def test_empty_or_unknown_report_is_never_pass(self):
        with self.assertRaises(EngineeringError):parse_drc('')

    def test_parity_detects_wrong_net(self):
        b={'footprints':[{'reference':'R1','pads':[{'number':'1','net':'WRONG'}]}]}
        n={'nets':[{'name':'VCC','nodes':[{'ref':'R1','pin':'1'}]}]}
        self.assertFalse(compare_netlist(b,n)['passed'])

    def test_ascii_spice_result(self):
        p=self.root/'raw';p.write_text('Flags: real\nNo. Variables: 2\nVariables:\n0 time time\n1 v(out) voltage\nValues:\n0 0.0\n 3.3\n1 0.1\n 3.2\n')
        r=parse_ascii_raw(p);self.assertEqual(r['rows'],[[0.,3.3],[.1,3.2]])

    def test_incomplete_spice_result_rejected(self):
        p=self.root/'raw';p.write_text('Flags: real\nNo. Variables: 2\nVariables:\n0 time time\n1 v(out) voltage\nValues:\n0 0.0\n')
        with self.assertRaises(EngineeringError):parse_ascii_raw(p)
