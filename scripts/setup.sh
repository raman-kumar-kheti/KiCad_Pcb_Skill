#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="${KICAD_PYTHON:-/usr/bin/python3}"

if [[ ! -x "$python_bin" ]]; then
  python_bin="$(command -v python3)"
fi

if [[ "${1:-}" == "--ipc" || "${1:-}" == "--venv" ]]; then
  default_venv="${XDG_DATA_HOME:-$HOME/.local/share}/kicad-engineering/venv"
  if [[ "${1:-}" == "--venv" && -n "${2:-}" ]]; then
    venv_dir="$2"
  else
    venv_dir="${KICAD_SKILL_VENV:-$default_venv}"
  fi
  if [[ ! -x "$venv_dir/bin/python" ]]; then
    "$python_bin" -m venv --system-site-packages "$venv_dir"
  fi
  "$venv_dir/bin/python" -m pip install --no-deps --no-build-isolation -e "$skill_dir"
  if [[ "${1:-}" == "--ipc" || "${2:-}" == "--ipc" || "${3:-}" == "--ipc" ]]; then
    "$venv_dir/bin/python" -m pip install 'kicad-python==0.3.0'
  fi
  "$venv_dir/bin/python" "$skill_dir/scripts/doctor.py"
  echo "External venv ready at: $venv_dir" >&2
  exit 0
fi

# Verify installed KiCad and Python environment.
"$python_bin" "$skill_dir/scripts/doctor.py"
