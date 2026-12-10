import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from build_examples import led


@unittest.skipUnless(shutil.which('kicad-cli') and importlib.util.find_spec('pcbnew'),'Real KiCad required')
class LEDWorkflow(unittest.TestCase):
    def test_schematic_to_manufacturing(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);report=led(root)
            self.assertTrue(report['parity']['passed']);self.assertTrue(report['drc']['passed']);self.assertEqual(report['unconnected'],0)
            self.assertTrue((root/'manufacturing'/'gerbers'/'led-F_Cu.gtl').stat().st_size>100)
            self.assertTrue((root/'manufacturing'/'drill'/'led.drl').exists())
            self.assertTrue((root/'manufacturing'/'bom.csv').exists())
