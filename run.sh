#!/usr/bin/env bash
# One-command start: creates a virtual environment on first use, installs requirements, opens the app.
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
exec streamlit run app.py "$@"
