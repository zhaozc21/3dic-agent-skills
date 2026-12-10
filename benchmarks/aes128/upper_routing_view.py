"""Convert the open stack's mirrored upper tier to a standard Nangate45 routing view."""

import argparse
from pathlib import Path
import re


MIRRORED_TRACK = re.compile(r"^TRACKS .* LAYER M[1-9]_m ;$")
LAYER = re.compile(r"(?<!\w)(M[1-9]|via[1-8]|Via[1-8])_m(?!\w)")
VIA_LAYER_ORDER = re.compile(r"(\+ LAYERS )(M\d+) (via\d+) (M\d+)")
VIA_ENCLOSURE = re.compile(r"(\+ ENCLOSURE )(\d+ \d+) (\d+ \d+)")
NDR = re.compile(r"^NONDEFAULTRULES .*?^END NONDEFAULTRULES\n", re.M | re.S)
VIA_SECTION = re.compile(r"^VIAS .*?^END VIAS\n", re.M | re.S)


def canonical_vias(match):
    entries = []
    for line in match[0].splitlines():
        if not re.search(r"\+ LAYERS M[1-9]_m via[1-8]_m M[1-9]_m ", line):
            continue
        line = LAYER.sub(r"\1", line)
        line = re.sub(r"(Via[1-8])_mArray", r"\1Array", line)
        line = VIA_LAYER_ORDER.sub(r"\1\4 \3 \2", line)
        entries.append(VIA_ENCLOSURE.sub(r"\1\3 \2", line))
    if not entries:
        raise ValueError("No mirrored PDN via definitions")
    return "\n".join((f"VIAS {len(entries)} ;", *entries, "END VIAS", ""))


def canonical_ndr(match):
    defaults = {}
    for line in match[0].splitlines():
        layer = re.fullmatch(r"\s*\+ LAYER (M[1-9]) WIDTH (\d+) SPACING (\d+)", line)
        if layer:
            defaults[layer[1]] = line
    if len(defaults) != 9 or match[0].count("\n    - ") != 1:
        raise ValueError("Unexpected CTS routing rule in upper tier")
    kept = [
        line for line in match[0].splitlines()
        if not re.match(r"\s*\+ LAYER ", line) or line in defaults.values()
    ]
    return "\n".join(kept) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--def-in", required=True, type=Path)
    parser.add_argument("--def-out", required=True, type=Path)
    parser.add_argument("--macro-in", required=True, type=Path)
    parser.add_argument("--macro-out", required=True, type=Path)
    args = parser.parse_args()
    stripped = "\n".join(
        line for line in args.def_in.read_text().split("\n")
        if not line.startswith("TRACKS ") or MIRRORED_TRACK.fullmatch(line)
    )
    converted, via_sections = VIA_SECTION.subn(canonical_vias, stripped)
    converted = NDR.sub(canonical_ndr, converted)
    converted = LAYER.sub(r"\1", converted)
    if via_sections != 1 or re.search(r"(?<!\w)(M10|hb_layer)\b", converted):
        raise ValueError("Upper route view retained an unexpected stack layer")
    with args.def_out.open("x") as stream:
        stream.write(converted)
    with args.macro_out.open("x") as stream:
        stream.write(LAYER.sub(r"\1", args.macro_in.read_text()))


if __name__ == "__main__":
    main()
