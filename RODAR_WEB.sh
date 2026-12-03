#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements-web.txt
python3 -m streamlit run app_web.py
