#!/usr/bin/env bash
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate && pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
uvicorn app.main:app --port 8000
