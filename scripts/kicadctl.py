#!/usr/bin/env python3
import sys
from pathlib import Path

_scripts_dir = str(Path(__file__).resolve().parent)
if _scripts_dir not in sys.path:
    sys.path.insert(0, _scripts_dir)

from kicad_engineering.cli import main

if __name__ == "__main__":
    main()
