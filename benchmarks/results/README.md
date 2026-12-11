# Released benchmark scores

Each JSON file contains one evaluator result or an array of results. Keep the
case version, model, Agent, run conditions, elapsed time and individual result
for each attempt. The site also reads the nine archived AES-128 results in
[`aes128/evidence/difficulty.json`](../aes128/evidence/difficulty.json).

The repository workflow uses these records to build the score site and its CSV
and JSON downloads. Practice results can be rendered locally with the same
`report` command.
