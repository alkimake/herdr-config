#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
if [ -n "$(git status --porcelain)" ]; then
    echo 'Commit or set aside repository changes before updating.' >&2
    exit 1
fi
git pull --ff-only
exec "$ROOT/install.sh" "$@"
