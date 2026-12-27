#!/bin/bash
set -euo pipefail

cd "$HOME/Desktop/snowtrust-analytics"

exec ./.venv/bin/python scripts/publish.py --source RAW
