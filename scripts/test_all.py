#!/usr/bin/env python3
import json
import sys
import unittest
from pathlib import Path

root=Path(__file__).resolve().parents[1]
suite=unittest.TestSuite()
for section in ['unit','integration','end-to-end']:
    suite.addTests(unittest.TestLoader().discover(str(root/'tests'/section)))
result=unittest.TextTestRunner(verbosity=2).run(suite)
report={'tests_run':result.testsRun,'failures':[(str(t),s) for t,s in result.failures],
        'errors':[(str(t),s) for t,s in result.errors],'skipped':[(str(t),s) for t,s in result.skipped],
        'success':result.wasSuccessful(),'scope':'Unit plus actual installed KiCad integration; GUI evidence is separate'}
out=root/'test-artifacts';out.mkdir(exist_ok=True);(out/'tests.json').write_text(json.dumps(report,indent=2))
sys.exit(0 if result.wasSuccessful() else 1)
