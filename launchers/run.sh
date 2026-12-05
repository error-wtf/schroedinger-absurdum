#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-python3}
case "$(uname -s)" in
    Darwin) default_data="$HOME/Library/Application Support/Schroedinger" ;;
    *) default_data="${XDG_DATA_HOME:-$HOME/.local/share}/schroedinger" ;;
esac
export SCHROEDINGER_DATA_DIR="${SCHROEDINGER_DATA_DIR:-$default_data}"
if [ "$#" -eq 0 ]; then
    if [ -n "${TERMUX_VERSION:-}" ]; then set -- sample --count 10; else set -- gui; fi
fi
exec "$PYTHON" -B -X utf8 engine.py "$@"
