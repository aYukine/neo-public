#!/usr/bin/env bash
# Start Neo (and the LLM server). Ctrl-C stops both.
cd "$(dirname "$0")"
[[ -x .venv/bin/python ]] || { echo "Run ./install.sh first."; exit 1; }
exec .venv/bin/python -m src.main "$@"