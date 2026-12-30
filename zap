#!/bin/sh
D=$(cd "$(dirname "$(readlink "$0" || echo "$0")")" && pwd)
[ -x "$D/mic" ] && [ "$D/mic" -nt "$D/mic.swift" ] || swiftc -O "$D/mic.swift" -o "$D/mic" || exit 1
exec python3 "$D/zap.py" "$@"
