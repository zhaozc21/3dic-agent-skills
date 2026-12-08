---
name: rtl-3d
description: Choose which proposed two-tier logic partition to replay and verify using routed timing, capacity, equivalence, and physical evidence.
---

# RTL-3D

Use this workflow when two or more candidate tier assignments are available and interface conditions, area, or bonding budgets can change the preferred layout. The unit of comparison is a candidate under one defined operating mode.

## Inputs

- A common reference netlist, the candidates' tier assignments, the legal die outline, and the area and cut-net budgets.
- The clocks, library corner, timing constraints, endpoint coverage requirements, and approved hold margins for each mode.
- Early timing estimates and at least one routed control or checked fallback measured with comparable settings.

## Workflow

1. Reject assignments that exceed the applicable area or bonding budget. List the allowed layouts and the critical paths affected by the change in each mode.
2. Compare estimated setup and hold with the nearby routed control. Use measurements from a comparable layout and mode when ranking uncertain candidates. Keep borderline candidates available for actual measurement, especially when early and routed results may disagree.
3. Put the candidates most likely to change the decision first in the replay queue. If a single layout can be measured under multiple constraint sets, reuse its geometry and extracted parasitics only where the physical context matches and evaluate each mode separately.
4. Use the routed result to verify assignment, functional equivalence, signal connectivity, geometry and constraint coverage. Check setup, hold, and total negative slack against the design's requirements.
5. For each mode, record the chosen candidate and measured result, or the verified fallback if all challengers fail or remain incomplete. Keep the reported endpoint and crossing nets that explain the decision.

Return the selected candidate by mode, the controlling constraint, and the associated native evidence. The early timing estimate supports replay priority. Acceptance comes from the routed check.

[RTL-3D paper](https://www.cse.cuhk.edu.hk/~byu/papers/C345-DAC2026-RTL-3D.pdf)
