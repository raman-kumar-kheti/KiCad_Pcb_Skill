#!/usr/bin/env python3
import json
from kicad_engineering.doctor import diagnose

if __name__ == "__main__":
    print(json.dumps(diagnose(), indent=2))
