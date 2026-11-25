#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
export EXERAIR_DB_DIR="$PWD/data"
echo "ExerAir database folder: $EXERAIR_DB_DIR"
exec flet run src/main.py
