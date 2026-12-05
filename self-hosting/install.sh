#!/bin/sh
set -eu
# --install-sdk, --wheelhouse and --init-catalog are parsed by install.py.
exec "${PYTHON:-python3}" "$(dirname "$0")/install.py" "$@"
