#!/usr/bin/env bash
set -euo pipefail
directory=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
binary=$(realpath -e "${AES_OPENROAD_BINARY:?Set AES_OPENROAD_BINARY to a built OpenROAD executable}")
args=("$@")
if (( ${#args[@]} )) && [[ ${args[-1]} == *.tcl && -f ${args[-1]} ]]; then
  export AES_OPENROAD_TCL_SCRIPT=$(realpath -e "${args[-1]}")
  args[-1]="$directory/openroad_tcl_startup.tcl"
fi
exec "$binary" "${args[@]}"
