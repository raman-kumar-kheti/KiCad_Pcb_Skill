#!/usr/bin/env python3
"""Copy a portable skill to an explicitly selected agent's discovery directory."""
import argparse
import shutil
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('destination',type=Path,help='e.g. /project/.agents/skills/kicad-engineering')
a=p.parse_args()
if a.destination.exists():p.error('Destination exists; refusing to overwrite an installed skill')
source=Path(__file__).resolve().parents[1]
if a.destination.resolve().is_relative_to(source):p.error('Destination cannot be inside source')
shutil.copytree(source,a.destination,ignore=shutil.ignore_patterns('.git','.github','.venv','__pycache__','*.egg-info','.kicad-agent','test-artifacts'))
print(a.destination.resolve())
