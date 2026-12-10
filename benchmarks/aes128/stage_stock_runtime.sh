#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
  printf 'Usage: bash stage_stock_runtime.sh INSTALLED_CONTAINER_IMAGE OUTPUT_DIR\n' >&2
  exit 2
fi

image=$1
out=$(realpath -m "$2")
mkdir "$out" "$out/lib"
podman run --rm --pull=never --network none --userns=keep-id \
  --security-opt label=disable --volume "$out:/repro" --entrypoint /bin/bash "$image" -c '
  set -euo pipefail
  cp /usr/bin/openroad /repro/openroad
  ldd /usr/bin/openroad |
    awk '\''$2=="=>" && $3 ~ /^\// {print $1,$3} $1 ~ /^\// {n=split($1,a,"/"); print a[n],$1}'\'' |
    while read -r library source; do cp -L "$source" "/repro/lib/$library"; done
  cp -a /usr/share/tcltk/tcl8.6 /repro/lib/tcl8.6
  dpkg-query -W libc6 libgomp1 libstdc++6 libtcl8.6 > /repro/ubuntu-packages.tsv
'
printf '%s  %s\n' 585b40bf769370c0a56770c294f7103c26eff363c5b71e6e2525f39021ea69a3 "$out/openroad" | sha256sum -c
cat > "$out/run-openroad" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
directory=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
export TCL_LIBRARY="$directory/lib/tcl8.6"
exec "$directory/lib/ld-linux-x86-64.so.2" --library-path "$directory/lib" "$directory/openroad" "$@"
SH
chmod 0755 "$out/run-openroad"
"$out/run-openroad" -version
(
  cd "$out"
  find lib -type f -print0 | sort -z | xargs -0 sha256sum
) > "$out/runtime-libraries.sha256"
