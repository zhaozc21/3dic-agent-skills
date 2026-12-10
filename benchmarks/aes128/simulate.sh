#!/usr/bin/env bash
set -euo pipefail

if (( $# < 3 )); then
  printf 'Usage: bash simulate.sh {rtl|gate} OUTPUT_DIR VERILOG_FILE [VERILOG_FILE ...]\n' >&2
  exit 2
fi

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
case $1 in
  rtl) model_args=(+define+AES_RTL_MODEL) ;;
  gate) model_args=() ;;
  *) printf 'Unknown AES simulation model %s\n' "$1" >&2; exit 2 ;;
esac
out=$2
shift 2
sources=()
for source in "$@"; do
  sources+=("$(realpath -e "$source")")
done
mkdir "$out"
cd "$out"
"${VERILATOR_EXE:-verilator}" --version > verilator.version
"${VERILATOR_EXE:-verilator}" --binary --timing --trace-vcd --trace-underscore --top-module verify_aes \
  --Mdir obj -j "${SIM_JOBS:-4}" -CFLAGS -std=c++20 -Wno-fatal \
  "+incdir+$(dirname "${sources[0]}")" "${model_args[@]}" \
  "$script_dir/verify_aes.sv" "${sources[@]}" > build.log 2>&1
obj/Vverify_aes > simulation.log 2>&1
test -s aes-workload.vcd
test "$(rg -c '^AES_CHECK .* PASS .* waited_cycles=11$' simulation.log)" = 2
cat simulation.log
