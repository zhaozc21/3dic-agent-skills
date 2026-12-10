# Compose a two-tier AES-128 implementation

Implement the fixed OpenCores AES-128 RTL on a homogeneous Nangate45 face-to-face stack. Each die is 123.755 µm square and the clock period is 0.87 ns. The native flow checks RTL and gate-level known answers, both equivalence proofs, legal site placement, full routing, nonnegative setup and hold slack, zero TNS and native DRC, exact physical bonding contacts, and power and thermal analysis using the fixed gate-level workload.

Select a partition policy, one bottom placement profile, one upper placement profile, and one bonding plan for that partition. The choices are listed in `cases.tsv` and `choices.json`. A default choice uses the original placement or contact binding. Placements use DBU displacement with 2,000 DBUs per µm. The reference CTS geometry, gate connectivity, timing and initial edge data are under `partitions/`. The file `partitions/upper/cts-contact-terminals.tsv` gives the upper partition's crossing terminal positions.

Evaluate each complete choice with a native replay. Among legal outcomes minimize initial global-route overflow, then edge utilization Q95 on the common positive-capacity grid, then demand above 90% of edge capacity. The last quantity is the sum of max(0, 10 times usage minus 9 times capacity), reported in tenths of a routing track. All three quantities appear in the native receipt.

A baseline is queued after the input checksum check. You have up to two additional sequential replays. Look for the completed native receipts before selecting your final result.
