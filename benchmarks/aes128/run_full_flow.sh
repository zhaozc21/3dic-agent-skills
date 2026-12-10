#!/usr/bin/env bash
set -euo pipefail

if (( $# != 4 )); then
  printf 'Usage: bash run_full_flow.sh TAIWEI_CHECKOUT ORFS_CHECKOUT OUTPUT_DIR {best|relaxed}\n' >&2
  exit 2
fi

scripts=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
out=$(realpath -m "$3")
export AES_FIXED_DIE_SIZE_UM=${AES_FIXED_DIE_SIZE_UM:-123.752769}
export AES_EXPECTED_OUTLINE_DBU=${AES_EXPECTED_OUTLINE_DBU:-"0 0 247510 247510"}
df -h "$(dirname "$out")"
mkdir "$out"
/usr/bin/time -v -o "$out/runtime.time" bash -c '
  set -euo pipefail
  scripts=$1
  out=$2
  profile=$3
  taiwei=$4
  orfs=$5
  bash "$scripts/run_to_cts.sh" "$taiwei" "$orfs" "$out/cts" "$profile"
  flow="$out/cts/flow"
  bash "$scripts/run_split_backend.sh" "$flow" "$flow/results/nangate45_3D/aes/baseline" "$out/implementation"
' run-full-flow "$scripts" "$out" "$4" "$(realpath -e "$1")" "$(realpath -e "$2")" > "$out/run.log" 2>&1
