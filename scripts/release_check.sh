#!/usr/bin/env bash
# Run every release gate locally. Exits non-zero on the first failure.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
echo "== validate";  python3 -m open_gtm validate > /dev/null && echo ok
echo "== tests";     python3 -m unittest discover -s tests -t .
echo "== secrets";   python3 scripts/check_secrets.py
echo "== package";   python3 -m open_gtm package --target claude
echo "All release checks passed."
