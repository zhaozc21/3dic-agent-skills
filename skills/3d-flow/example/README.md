# Local two-tier placement example

This original synthetic example has two movable cells, one blocked row segment, and one signal. The original same-tier fallback has a wire cost of 22. The starting geometry has an overlap.

Copy this directory's case.json and the 3D-Flow SKILL.md to an empty working directory. Install OR-Tools 9.14.6206 in a Python 3.11 environment, then run the example in the Skill with that interpreter.

```sh
python3.11 -c 'from pathlib import Path; exec(Path("SKILL.md").read_text().split(chr(96)*3+"python",1)[1].split(chr(96)*3,1)[0].strip())'
```

The output candidate.json leaves M1 at its starting coordinates on the top tier and transfers M2 to the bottom tier at its starting coordinates. Total planar displacement is zero. The affected wire cost falls to 12 with a valid terminal assignment.

The example uses a row grid in arbitrary integer units. A physical design can add explicit site pitch, allowed tier transfers, and budgets for protected nets.
