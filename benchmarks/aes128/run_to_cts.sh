#!/usr/bin/env bash
set -euo pipefail

check_input_revisions() {
  if [[ $(git -C "$1" rev-parse HEAD) != 92420e3889216c65aa5518e9de7efc94f9776c81 ]]; then
    printf 'Incorrect TaiWei Pin-3D revision at %s\n' "$1" >&2
    return 1
  fi
  if [[ $(git -C "$2" rev-parse HEAD) != 568eb04da9173695d6bfc1b10ba868e0b6b8a9fa ]]; then
    printf 'Incorrect ORFS-Research revision at %s\n' "$2" >&2
    return 1
  fi
}

if [[ $# == 3 && $1 == --check-inputs ]]; then
  check_input_revisions "$2" "$3"
  exit
fi

if (( $# != 4 )); then
  printf 'Usage: bash run_to_cts.sh TAIWEI_CHECKOUT ORFS_CHECKOUT OUTPUT_DIR {best|relaxed}\n' >&2
  exit 2
fi

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
taiwei=$(realpath -e "$1")
orfs=$(realpath -e "$2")
out=$(realpath -m "$3")
check_input_revisions "$taiwei" "$orfs"
export OPENROAD_EXE=$(command -v "${OPENROAD_CTS_EXE:-openroad}")
export YOSYS_EXE=$(command -v "${YOSYS_EXE:-yosys}")
export PYTHON_EXE=$(command -v "${PYTHON_EXE:-python3}")
export LC_ALL=C ORFS_DIR="$orfs" NUM_CORES=8 CORE_UTILIZATION=60 CLK_PERIOD=0.87 MAX_ROUTING_LAYER=M1_m
export PAR_BAL_HI=1.5
case $4 in
  best) export PAR_BAL_LO=1 PAR_BAL_ITERATION=2 ;;
  relaxed) export PAR_BAL_LO=1.5 PAR_BAL_HI=1.6 PAR_BAL_ITERATION=2 ;;
  *) printf 'Unknown tier partition policy %s\n' "$4" >&2; exit 2 ;;
esac
export AES_STOP_AFTER_CTS=1
unset DISPLAY START_FROM SKIP_2D_PART REUSE_2DPART_FROM_VARIANT AES_GRT_NATIVE_EDGES
export AES_CLOCK_SINK_SCRIPT="$script_dir/clock_sinks.tcl"
umask 022

df -h "$(dirname "$out")"
mkdir "$out" "$out/flow"
git -C "$taiwei" archive HEAD | tar -x -C "$out/flow"
cd "$out/flow"
git apply "$script_dir/taiwei-cts-sink-evidence.patch" "$script_dir/taiwei-fixed-footprint.patch" "$script_dir/taiwei-placement-profiles.patch"
{
  printf 'partition=%s\n' "$4"
  git -C "$taiwei" rev-parse HEAD
  git -C "$orfs" rev-parse HEAD
  "$OPENROAD_EXE" -version
  "$YOSYS_EXE" -V
  "$PYTHON_EXE" --version
} > "$out/toolchain.txt"
/usr/bin/time -o "$out/cts.time" -v \
  bash test/openroad/ORD_3D_NEW_FLOW.sh nangate45_3D baseline openroad aes > "$out/cts.log" 2>&1
result="$PWD/results/nangate45_3D/aes/baseline"
for suffix in def sdc v; do
  test -s "$result/4_cts.$suffix"
done
sha256sum "$result"/4_cts.{def,sdc,v} "$result/1_synth.v" "$result/partition.txt" > "$out/cts.sha256"
