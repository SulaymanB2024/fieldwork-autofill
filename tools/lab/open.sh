#!/bin/sh
# One command: open the visible Fieldwork test browser.
here=$(cd "$(dirname "$0")" && pwd)
main=$(dirname "$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)")
exec "$main/.venv/bin/python" -B "$here/open.py" "$@"
