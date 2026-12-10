#!/usr/bin/env bash
set -euo pipefail

if (( $# != 3 )); then
  printf 'Usage: bash run_split_backend.sh TAIWEI_FLOW CTS_RESULT_DIR OUTPUT_DIR\n' >&2
  exit 2
fi

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
flow=$(realpath -e "$1")
cts=$(realpath -e "$2")
out=$(realpath -m "$3")
export OPENROAD_EXE=$(command -v "${OPENROAD_EXE:-openroad}")
export YOSYS_EXE=$(command -v "${YOSYS_EXE:-yosys}")
export PYTHON_EXE=$(command -v "${PYTHON_EXE:-python3}")
export VERILATOR_EXE=$(command -v "${VERILATOR_EXE:-verilator}")
hotspot=$(command -v "${HOTSPOT_EXE:-hotspot}")
example=$(realpath -e "${HOTSPOT_EXAMPLE:?Set HOTSPOT_EXAMPLE to the pinned HotSpot example directory}")
export AES_TIER_PLATFORM="$flow/platforms/nangate45_3D"
export AES_CTS_PREFIX="$cts/4_cts"
export AES_PREP_DIR="$out/prepared" AES_STACK_DIR="$out/stack"
export LC_ALL=C
if [[ -v AES_CONTACT_OVERRIDES ]]; then
  AES_CONTACT_OVERRIDES=$(realpath -e "$AES_CONTACT_OVERRIDES")
fi
if [[ -v AES_CELL_CHANGES ]]; then
  AES_CELL_CHANGES=$(realpath -e "$AES_CELL_CHANGES")
fi
if [[ -v AES_LATE_CELL_CHANGES ]]; then
  AES_LATE_CELL_CHANGES=$(realpath -e "$AES_LATE_CELL_CHANGES")
fi
umask 022

mkdir "$out" "$out"/{prepared,bottom,upper,stack,grade}
rtl="$flow/designs/src/aes"
sources=("$rtl"/aes_cipher_top.v "$rtl"/aes_key_expand_128.v "$rtl"/aes_rcon.v "$rtl"/aes_sbox.v)
cell_lib="$flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib"
bash "$here/simulate.sh" rtl "$out/rtl-sim" "${sources[@]}" > "$out/rtl-sim.log"
for tier in bottom upper; do
  AES_PREP_TIER=$tier "$OPENROAD_EXE" -threads 8 -no_init -exit "$here/prepare_dies.tcl" > "$out/prepared/$tier.log" 2>&1
  test -s "$out/prepared/$tier.def"
done
"$PYTHON_EXE" "$here/upper_routing_view.py" --def-in "$out/prepared/upper.def" \
  --def-out "$out/prepared/upper-canonical.def" \
  --macro-in "$AES_TIER_PLATFORM/lef_upper/NangateOpenCellLibrary.macro.mod.upper.lef" \
  --macro-out "$out/prepared/upper.lef"

route_dies() {
  local directory=$1 stage=$2 tier pid failed=0
  local pids=()
  for tier in bottom upper; do
    mkdir -p "$directory/$tier"
    AES_ROUTE_TIER=$tier AES_ROUTE_DIR="$directory/$tier" AES_ROUTE_STAGE=$stage \
      "$OPENROAD_EXE" -threads 8 -no_init -exit "$here/route_die.tcl" > "$directory/$tier/route.log" 2>&1 &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do
    wait "$pid" || failed=1
  done
  if (( failed )); then
    printf 'See per-die %s route logs under %s\n' "$stage" "$directory" >&2
    return 1
  fi
}

initial_route="$out"
lower_bond_access=()
if [[ "${AES_LOWER_BOND_ESCAPE:-0}" == 1 || -v AES_LATE_CELL_CHANGES ]]; then
  initial_route="$out/initial-global-route"
  AES_LOWER_BOND_ESCAPE=0 route_dies "$initial_route" global
  if [[ "${AES_LOWER_BOND_ESCAPE:-0}" == 1 ]]; then
    "$OPENROAD_EXE" -threads 8 -no_init -exit "$here/reserve_lower_bond_layer.tcl" > "$out/prepared/lower-bond-layer.log" 2>&1
    lower_bond_access=(--bottom-bond-access M9)
  fi
  if [[ -v AES_LATE_CELL_CHANGES ]]; then
    export AES_CELL_CHANGES="$AES_LATE_CELL_CHANGES"
  fi
fi
route_dies "$out" both
for tier in bottom upper; do
  test -s "$out/$tier/routed.def"
  test -s "$initial_route/$tier/grt-edges.tsv"
done
"$PYTHON_EXE" "$here/assemble_dies.py" --reference "$out/prepared/stack.def" \
  --bottom "$out/bottom/routed.def" --upper "$out/upper/routed.def" \
  --bonds "$out/prepared/bonds.tsv" --out "$out/stack/final.def" "${lower_bond_access[@]}"
cp "$cts/4_cts.sdc" "$out/stack/final.sdc"
"$OPENROAD_EXE" -threads 8 -no_init -exit "$here/extract_stack.tcl" > "$out/stack/extract.log" 2>&1

{
  printf 'read_liberty -ignore_miss_func -ignore_miss_dir "%s"\n' "$AES_TIER_PLATFORM/lib_bottom/NangateOpenCellLibrary_typical.bottom.lib"
  printf 'read_liberty -ignore_miss_func -ignore_miss_dir "%s"\n' "$AES_TIER_PLATFORM/lib_upper/NangateOpenCellLibrary_typical.upper.lib"
  printf 'write_verilog -noattr "%s"\n' "$out/functional-gates.v"
} > "$out/liberty-to-verilog.ys"
"$YOSYS_EXE" -Q -T -s "$out/liberty-to-verilog.ys" > "$out/liberty-to-verilog.log"
bash "$here/simulate.sh" gate "$out/gate-sim" "$out/functional-gates.v" "$out/stack/final.v" > "$out/gate-sim.log"

export AES_AUDIT_DIR="$out/grade" AES_FINAL_PREFIX="$out/stack/final"
export AES_GATE_VCD="$out/gate-sim/aes-workload.vcd"
"$OPENROAD_EXE" -threads 8 -no_init -exit "$here/audit_route.tcl" > "$out/route-audit.log" 2>&1
rg -q '^AES_ROUTE_AUDIT_COMPLETE$' "$out/route-audit.log"
outline=()
if [[ -v AES_EXPECTED_OUTLINE_DBU ]]; then
  read -r -a bounds <<< "$AES_EXPECTED_OUTLINE_DBU"
  outline=(--outline-dbu "${bounds[@]}")
fi
"$PYTHON_EXE" "$here/check_placement.py" "$out/grade" "${outline[@]}"
"$PYTHON_EXE" "$here/check_contacts.py" --expected "$out/prepared/bonds.tsv" --routed "$out/grade/hbt.tsv" \
  --out "$out/grade/contact-readback.json"
{
  head -n 1 "$initial_route/bottom/grt-edges.tsv"
  tail -n +2 "$initial_route/bottom/grt-edges.tsv" | sed 's/^/bottom\//'
  tail -n +2 "$initial_route/upper/grt-edges.tsv" | sed 's/^/upper\//'
} > "$out/grade/grt-edges.tsv"

"$PYTHON_EXE" "$here/prove_equivalence.py" --yosys "$YOSYS_EXE" --liberty "$cell_lib" \
  --mapped "$cts/1_synth.v" --candidate "$out/stack/final.v" --out "$out/post-route-equivalence"
"$PYTHON_EXE" "$here/prove_equivalence.py" --yosys "$YOSYS_EXE" --liberty "$cell_lib" \
  --rtl "${sources[@]}" --candidate "$cts/1_synth.v" --out "$out/rtl-equivalence"
"$PYTHON_EXE" "$here/thermal.py" --audit "$out/grade" --hotspot "$hotspot" --example "$example" --out "$out/thermal"
sha256sum "$out/stack"/final.{def,sdc,v,spef} > "$out/physical.sha256"
"$PYTHON_EXE" "$here/summarize_run.py" "$out" "$initial_route/bottom/route.log" "$out/bottom/route.log" \
  --upper-global-route-log "$initial_route/upper/route.log" --upper-detail-route-log "$out/upper/route.log"
