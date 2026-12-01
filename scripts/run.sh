#!/bin/sh
# Picks the Python interpreter and runs the named script from this folder; silent if there is none.
if [ "$OS" = "Windows_NT" ]; then py=python
elif command -v python3 >/dev/null 2>&1; then py=python3
elif command -v python >/dev/null 2>&1; then py=python
else exit 0; fi
script=$1
shift
exec "$py" "$(dirname "$0")/$script" "$@"
