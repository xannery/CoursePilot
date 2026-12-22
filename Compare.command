#!/bin/bash
set -e
cd "$(dirname "$0")"
/usr/local/bin/ollama show qwen2.5:3b >/dev/null
/opt/anaconda3/bin/python compare.py --model qwen2.5:3b
