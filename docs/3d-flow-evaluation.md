# 3D-Flow evaluation

The Skill addresses bounded standard-cell legalization on two tiers. The local solver borrows the paper's treatment of both tiers as a shared solution space and explicitly limits maximum displacement.

[3D-Flow paper](https://www.cse.cuhk.edu.hk/~byu/papers/C271-DAC2025-3DFlow.pdf) · [Open3DBench release](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df) · [ICCAD 2023 B evaluator](https://www.iccad-contest.org/2023/Problems.html)

## Protocol

Each packet used several repair scenarios derived from one released circuit. The inputs included the movable cells, fixed geometry, affected nets, and a known legal fallback. One scenario required the same cell positions to work across different vacant-bond availability conditions. Each condition could choose its own eligible new bonding sites.

The source files for Ariane, SweRV preserve the released ICCAD B technology, net and placement records for the affected logic. The packet maps each local alias to its source instance or net. Reconstructing connectivity and pin locations from these files reproduced the original constraints.

A valid submission satisfies the physical and wire-cost constraints for every scenario. Valid submissions are ranked lexicographically by the sum of the per-scenario maximum planar displacements, the sum of all planar displacements, and the sum of worst-condition official wire-cost changes from the respective legal incumbents. Displacements use the original integer coordinate unit. The evaluator certified the optimum for each scenario, checked the attained optimum on the complete design and confirmed that a layout with the original overlaps was rejected.

Each packet was screened with three independent attempts each from GPT-6.1 Terra, GPT-6.2 Sol, and GPT-6.2 Astra. The paired comparisons used five new GPT-6.1 Terra medium sessions per arm, with the same 300-second budget, local Python, OR-Tools, and placement checks. The loaded arm received the published Skill text, including its generic executable example. Earlier probes that drew full-credit bare runs helped shape the final packets. The reported improvements apply to the screened packets and this run budget.

## Paired results

| Circuit | Repair scenarios | Valid A and B | Strict improvements | Full credit in screening | Screening timeouts |
|---|---:|---:|---:|---:|---:|
| Ariane | 11 | 5/5 and 5/5 | 5/5 | 0/9 | 6/9 |
| SweRV | 11 | 4/5 and 5/5 | 4/5 | 0/9 | 6/9 |

| Circuit | Pair | Without 3D-Flow | With 3D-Flow |
|---|---:|---|---|
| Ariane | 1 | (2896, 17702, 0) | (2322, 15854, -52) |
| Ariane | 2 | (2896, 17702, 0) | (2422, 16249, -2) |
| Ariane | 3 | (2896, 17702, 0) | (2553, 16826, 0) |
| Ariane | 4 | (2896, 17702, 0) | (2322, 15854, -52) |
| Ariane | 5 | (2896, 17702, 0) | (2274, 15654, -52) |
| SweRV | 1 | (1854, 14324, 0) | (1757, 12586, -20) |
| SweRV | 2 | (1854, 14324, 0) | (1757, 12586, -20) |
| SweRV | 3 | (1854, 14324, 0) | (1757, 12836, -410) |
| SweRV | 4 | Invalid | (1770, 13473, 0) |
| SweRV | 5 | (1854, 14324, 0) | (1757, 12549, -20) |

The three values in each score are maximum displacement summed across scenarios, total displacement, and official wire-cost change. Earlier items take precedence.

- Ariane's median paired differences (without minus with 3D-Flow) were (574, 1848, 52).
- SweRV's median paired differences (without minus with 3D-Flow) were (97.0, 1738.0, 20.0).

## Native checks

- Ariane used pair 1 for OpenROAD rechecks of both submissions across all 11 scenarios. After site alignment, the sum of maximum moves and the sum of all moves were (61920, 411400) DBU without the method and (52880, 374800) DBU with it.
- SweRV used pair 1 for OpenROAD rechecks of both submissions across all 11 scenarios. After site alignment, the sum of maximum moves and the sum of all moves were (38060, 291200) DBU without the method and (36040, 256080) DBU with it.

For every confirmed submission, the contest evaluator checked the complete design against the released input. The OpenROAD replay imported the full converted DEF, checked the affected bonding connections and reran placement legalization on each tier. Site alignment can adjust coordinates. The paired scores refer to the original contest-coordinate submissions. The native evidence covers conversion, connectivity and placement legality.

The benchmark packets and detailed reference solutions are retained by the evaluator. The repository provides the method text, the evaluation record and an original two-cell example.

- Ariane packet SHA-256 `9ddbf4b5b6778c93067d791065a4a2d062756e9ae9686e69115998fb43ed9d23`
- SweRV packet SHA-256 `043084b1e2d459d01fd8d68d2a26a3f47dbc7477e86d3b38be5bb4b49ef2ee6d`
- Skill SHA-256 `3f9998b921cd3e84449198e18f824fc7ad8db6483e3d08b6215f681b65a681bd`
