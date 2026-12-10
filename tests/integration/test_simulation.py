import math
import shutil
import tempfile
import unittest
from pathlib import Path
from kicad_engineering.simulation import simulate

@unittest.skipUnless(shutil.which('ngspice'),'Optional ngspice executable not installed')
class SimulationTests(unittest.TestCase):
    def test_dc_op_sweep_ac_transient(self):
        assets=Path(__file__).resolve().parents[2]/'assets'/'simulation'
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            results={name:simulate(assets/(name+'.cir'),root/name)['data'] for name in ['divider','dc-sweep','ac-filter','transient']}
            op=results['divider'];idx=next(v['index'] for v in op['variables'] if v['name']=='v(out)')
            self.assertAlmostEqual(op['rows'][0][idx],2.5,places=8)
            sweep=results['dc-sweep'];idx=next(v['index'] for v in sweep['variables'] if v['name']=='v(out)')
            self.assertAlmostEqual(sweep['rows'][-1][idx],2.5,places=8)
            ac=results['ac-filter'];idx=next(v['index'] for v in ac['variables'] if v['name']=='v(out)')
            self.assertTrue(ac['complex']);self.assertLess(math.hypot(*ac['rows'][-1][idx]),0.02)
            tr=results['transient'];idx=next(v['index'] for v in tr['variables'] if v['name']=='v(out)')
            self.assertGreater(tr['rows'][-1][idx],0.99)
