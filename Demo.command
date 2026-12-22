#!/bin/bash
set -e
cd "$(dirname "$0")"
demo_dir=$(mktemp -d)
export SHOP_DB="$demo_dir/demo.db"
echo "Временная база демонстрации: $SHOP_DB"
exec ./Start.command
