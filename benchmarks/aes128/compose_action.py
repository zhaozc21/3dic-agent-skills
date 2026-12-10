"""Compose one native replay from independently allowed physical choices."""

import json
from pathlib import Path


FIELDS = ("partition", "bottom", "upper", "contacts")
HEADER = "tier\tinstance\tmaster\tdx_dbu\tdy_dbu\n"


def compose(proposal, manifest, assets, cell_file):
    if not isinstance(proposal, dict) or set(proposal) != set(FIELDS):
        raise ValueError("A design must select a partition, both tier placements and contacts")
    if any(not isinstance(proposal[field], str) for field in FIELDS):
        raise ValueError("Physical choice identifiers must be strings")
    try:
        partition = manifest[proposal["partition"]]
        parts = [partition[field][proposal[field]] for field in FIELDS[1:]]
    except KeyError as error:
        raise ValueError("The physical choice does not belong to the selected partition") from error

    action = partition["policy"].copy()
    rows = []
    for field, path in zip(FIELDS[1:3], parts[:2]):
        if path is not None:
            header, _, contents = (assets / path).read_text().partition("\n")
            if header + "\n" != HEADER or any(not line.startswith(field + "\t") for line in contents.splitlines()):
                raise ValueError("The placement input has incorrect tier data")
            rows.append(contents)
    if rows:
        cell_file.write_text(HEADER + "".join(rows))
        action["cells"] = str(cell_file)
    if parts[2] is not None:
        action["bonds"] = str(assets / parts[2])
    return "-".join(proposal[field] for field in FIELDS), action


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--choices", type=Path, required=True)
    parser.add_argument("--proposal", type=Path, required=True)
    parser.add_argument("--cells", type=Path, required=True)
    args = parser.parse_args()
    choices = args.choices.resolve(strict=True)
    candidate, action = compose(json.loads(args.proposal.read_text()), json.loads(choices.read_text()),
                                choices.parent, args.cells.resolve())
    print(json.dumps({"candidate": candidate, "action": action}, indent=2))
