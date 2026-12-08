---
name: btassign
description: Reassign face-to-face hybrid bonding terminals by resolving shared site and escape-route conflicts and checking local routing capacity.
---

# BTAssign

Use this workflow when cell placement is available and cross-tier signals compete for bonding terminals or for the available routes leaving those terminals.

## Inputs

- A map of cross-tier nets, their endpoints on both tiers, and the allowed bonding sites.
- Tier-to-tier coordinate transforms, site pitch, clearances, permitted movement, fixed assignments, and remaining escape capacity.
- A legal starting assignment and a cost rule for comparing layouts.

## Workflow

1. Use a consistent coordinate frame for both tiers. Screen candidate sites for the movement budget, spacing, occupancy and access on both sides. Keep capacity already occupied by fixed signals in the calculation.
2. Group signals connected through a contested site or escape route. Within each group, allow a legal move that frees a resource for another signal. Score the combined assignment, including any move that increases one signal's cost.
3. Check proposed assignments together for unique site use, clearances and simultaneous escape capacity. Recalculate the cost against the original assignment under the same scoring rule.
4. If native routing is available, reroute the affected nets on both tiers and inspect the exact layout. Report the checked net scope, connectivity and relevant new violations alongside the estimated cost.

Return net-to-terminal assignments, the affected routes, constraint checks, and a before-and-after comparison. Preserve a legal fallback when a candidate fails or a reroute is incomplete.

[BTAssign paper](https://www.cse.cuhk.edu.hk/~byu/papers/C202-ISPD2024-BTAssign.pdf)
