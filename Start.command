#!/bin/bash
set -e
cd "$(dirname "$0")"
PY=/opt/anaconda3/bin/python
export MODEL=qwen2.5:3b
if ! /usr/local/bin/ollama show "$MODEL" >/dev/null; then
  echo "Запусти Ollama и проверь ollama list"
  exit 1
fi
if [[ "$1" == eval ]]; then
  "$PY" evaluate.py
  exit
fi
(sleep 3; open http://127.0.0.1:8088) &
exec "$PY" -m uvicorn app:app --host 127.0.0.1 --port 8088
