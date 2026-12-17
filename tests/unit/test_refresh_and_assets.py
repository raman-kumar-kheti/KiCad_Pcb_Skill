import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kicad_engineering import refresh, sexpr
from kicad_engineering.errors import EngineeringError, Unsupported
from kicad_engineering.project import create


SKILL_ROOT = Path(__file__).resolve().parents[2]


class RefreshAndAssetsTests(unittest.TestCase):
    def test_no_venv_inside_skill_directory(self):
        self.assertFalse((SKILL_ROOT / '.venv').exists())

    def test_asset_templates_parse_cleanly(self):
        pro = json.loads((SKILL_ROOT / 'assets' / 'project-templates' / 'minimal-2layer.kicad_pro').read_text())
        self.assertEqual(pro['meta']['version'], 1)
        sym = sexpr.load(SKILL_ROOT / 'assets' / 'symbols' / 'Templates.kicad_sym')
        self.assertEqual(sym[0], 'kicad_symbol_lib')
        mod = sexpr.load(SKILL_ROOT / 'assets' / 'footprints' / 'Templates.pretty' / 'SMD_0805_Pad_Example.kicad_mod')
        self.assertEqual(mod[0], 'footprint')
        if importlib.util.find_spec('pcbnew'):
            import pcbnew
            fp = pcbnew.FootprintLoad(str(SKILL_ROOT / 'assets' / 'footprints' / 'Templates.pretty'), 'SMD_0805_Pad_Example')
            self.assertIsNotNone(fp)
            self.assertEqual(len(list(fp.Pads())), 2)

    def test_refresh_rejects_unsaved_window(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            create(root, 'demo')
            pcb = root / 'demo.kicad_pcb'
            fake_gui = mock.Mock()
            with mock.patch('kicad_engineering.refresh.X11', return_value=fake_gui), \
                 mock.patch('kicad_engineering.refresh.find_windows', return_value=[{'id': '123', 'title': '*demo — PCB Editor', 'pid': 999}]):
                with self.assertRaises(EngineeringError):
                    refresh.refresh_editor(pcb, root, mode='reopen')

    def test_refresh_reopens_clean_open_window_and_zooms(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            create(root, 'demo')
            pcb = root / 'demo.kicad_pcb'
            fake_gui = mock.Mock()
            with mock.patch('kicad_engineering.refresh.X11', return_value=fake_gui), \
                 mock.patch('kicad_engineering.refresh.find_windows', return_value=[{'id': '123', 'title': 'demo — PCB Editor', 'pid': 999}]), \
                 mock.patch('kicad_engineering.refresh.save_close') as sc, \
                 mock.patch('kicad_engineering.refresh.assert_closed') as ac, \
                 mock.patch('kicad_engineering.refresh.launch', return_value={'windows': [{'id': '456', 'title': 'demo — PCB Editor', 'pid': 1000}]}) as ln:
                res = refresh.refresh_editor(pcb, root, mode='reopen', zoom_fit=True)
                sc.assert_called_once_with('123', pcb.resolve())
                ac.assert_called_once_with(pcb.resolve())
                ln.assert_called_once_with(pcb.resolve(), 'pcb', root)
                fake_gui.key.assert_called_once_with('456', 'Home')
                self.assertEqual(res['backend'], 'gui-reload')
                self.assertTrue(res['reopened'])
                self.assertTrue(res['zoom_fit'])

    def test_refresh_ipc_mode_fails_cleanly_when_unavailable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            create(root, 'demo')
            pcb = root / 'demo.kicad_pcb'
            with self.assertRaises(Unsupported):
                refresh.refresh_editor(pcb, root, mode='ipc')

    def test_pcb_text_polygon_logo_and_gerbview_editor(self):
        from kicad_engineering.application import EDITORS
        self.assertEqual(EDITORS.get('gerber'), 'gerbview')
        if not importlib.util.find_spec('pcbnew'):
            self.skipTest('pcbnew required')
        from PIL import Image
        from kicad_engineering.pcb import PCB
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            create(root, 'demo')
            img = root / 'logo.png'
            im = Image.new('L', (8, 8), 255)
            for x in range(2, 6):
                for y in range(2, 6):
                    im.putpixel((x, y), 0)
            im.save(img)
            b = PCB(root / 'demo.kicad_pcb')
            b.add_footprint('Resistor_SMD:R_0805_2012Metric', 'R1', [30, 30], value='1k', nets={'1': 'VCC', '2': 'GND'})
            pin_lbls = b.label_footprint_pins('R1', labels={'1': 'VCC', '2': 'GND'}, offset=[0.0, -2.0], size=0.8)
            self.assertEqual(len(pin_lbls), 2)
            b.text('BOARD_NAME v1.0', [50, 40], layer='F.SilkS', size=1.2, angle=90, bold=True)
            b.polygon([[10, 10], [15, 10], [15, 15], [10, 15]], layer='F.SilkS', filled=True)
            ids = b.logo_from_image(img, [60, 60], width_mm=4.0, layer='F.SilkS')
            self.assertTrue(len(ids) > 0)
            info = b.inspect()
            self.assertEqual(info['footprints'][0]['footprint'], 'Resistor_SMD:R_0805_2012Metric')
            b.save()

    def test_internal_agent_state_uses_scratch_not_project_dir(self):
        from kicad_engineering import state
        from kicad_engineering.recovery import checkpoint
        with tempfile.TemporaryDirectory() as scratch_td, tempfile.TemporaryDirectory() as proj_td:
            root = Path(proj_td)
            create(root, 'clean')
            with mock.patch.dict(os.environ, {'KICAD_AGENT_SCRATCH_DIR': scratch_td}):
                with state.project_lock(root):
                    cp = checkpoint(root)
                    state.record(root, {'ok': True})
                self.assertFalse((root / '.kicad-agent').exists())
                self.assertTrue(Path(cp['path']).is_relative_to(Path(scratch_td).resolve()))

    def test_gui_erc_dismisses_modal_dialog_on_save_failure(self):
        from kicad_engineering import gui_validation
        with tempfile.TemporaryDirectory() as scratch_td, tempfile.TemporaryDirectory() as proj_td:
            root = Path(proj_td)
            create(root, 'demo')
            sch = root / 'demo.kicad_sch'
            fake_gui = mock.Mock()
            fake_gui.windows.return_value = [
                {'id': '1', 'title': 'demo — Schematic Editor', 'pid': 42},
                {'id': '2', 'title': 'Electrical Rules Checker', 'pid': 42},
                {'id': '3', 'title': 'Save Report to File', 'pid': 42},
            ]
            fake_gui.active.return_value = {'id': '3'}
            fake_api = mock.Mock()
            fake_run_node = mock.Mock()
            fake_run_node.get_name.return_value = 'Run ERC'
            fake_run_node.get_state_set.return_value.contains.return_value = True
            fake_api.nodes.return_value = [([0], fake_run_node)]
            fake_api.named_action.side_effect = [None, None, None, EngineeringError('no save btn'), None]
            import itertools
            t_vals = itertools.chain([0.0] * 12, itertools.repeat(999.0))
            with mock.patch.dict(os.environ, {'KICAD_AGENT_SCRATCH_DIR': scratch_td}), \
                 mock.patch('kicad_engineering.gui_validation.launch'), \
                 mock.patch('kicad_engineering.gui_validation.belongs', side_effect=lambda w, d: w['id'] == '1'), \
                 mock.patch('kicad_engineering.gui_validation.X11', return_value=fake_gui), \
                 mock.patch('kicad_engineering.gui_validation.Accessibility', return_value=fake_api), \
                 mock.patch('kicad_engineering.gui_validation.capture'), \
                 mock.patch('kicad_engineering.gui_validation.time.sleep'), \
                 mock.patch('kicad_engineering.gui_validation.time.monotonic', side_effect=t_vals):
                with self.assertRaises(EngineeringError):
                    gui_validation.erc(sch, None, root)
                fake_gui.key.assert_any_call('3', 'Escape')
