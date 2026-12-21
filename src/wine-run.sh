#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
BASE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export WINEPREFIX="${PDD_WINEPREFIX:-$BASE/prefix}"
export WINEARCH=win32
export WINESKIN_LIB_PATH_FOR_FALLBACK="$BASE/runtime/extra-libs"
export WINEDEBUG=-all
export DYLD_FALLBACK_LIBRARY_PATH="$BASE/runtime/extra-libs:/usr/lib"
export WINEDLLOVERRIDES='mscoree,mshtml,winemenubuilder.exe=d;concrt140,msvcp140,msvcp140_atomic_wait,vcruntime140=n,b'
exec "$BASE/runtime/wswine.bundle/bin/wine" "$@"
