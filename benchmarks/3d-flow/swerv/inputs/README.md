# 3D-Flow blind placement task

Read PROMPT.md and case.json. Return a JSON object matching response-schema.json.
Install the pinned Python dependency in an isolated environment for the programming
protocol. The local check verifies placement and estimates the affected wire cost.
The original competition evaluator grades the complete design on the host.

The accompanying checker-host archive contains the evaluator's implementation of
the visible one-query check. Keep it outside the participant's file namespace.
Extract it to a host directory and set THREE_D_FLOW_CHECKER_HOST to the absolute
path of that directory's source_packet_check.py when invoking the checker. The
participant can run the documented check command through the host.
The host archive contains neither an optimum nor the official full-design input.
