# RTL-3D · JPEG

Choose a tier assignment for the public JPEG encoder under four timing
conditions. The open evaluator uses six frozen routed layouts, with two of
them carrying known physical violations. Each attempt has seven minutes
and may request two native replays. During a replay, OpenROAD reads the
same routed checkpoint, verifies signal connections, extracts parasitics
and measures all four timing conditions. It reports the DRC result from
the operator's native calibration of those identical checkpoint bytes.

[Task and submission format](inputs/PROMPT.md) ·
[Timing conditions and capacity limits](inputs/replay-planning-inputs/scopes.json)

Use the same OpenROAD and Yosys versions and configuration fields as in the
[TPU 4×4 guide](../tpu-4x4/README.md). Use a separate calibration directory
for JPEG and set `tier.calibration` to that directory's `calibration.json`.

```bash
python3.12 -m benchmarks calibrate rtl-3d-jpeg --config local-config.json \
  --workers 3 --out runs/jpeg-calibration
python3.12 -m benchmarks run rtl-3d-jpeg --model MODEL --effort medium \
  --config local-config.json --out runs/jpeg-trial
```

The calibration checks logical equivalence, routing rules, cross-tier
connections and slack. The conditions cover normal operation, reset release,
tight output timing, and a late quantizer. Each has a separate reference
and performance comparator. The score averages the four conditions.
The run and prepare commands expand compressed inputs into the same
question files used in the timed trials.

The [JPEG RTL and notice](https://github.com/CODA-Team/TaiWei-Pin-3D/tree/92420e3889216c65aa5518e9de7efc94f9776c81/designs/src/jpeg)
come from TaiWei Pin-3D. The archived layouts originated in an Innovus
implementation. The bundled open evaluator rereads their coordinates and
physical connections, extracts parasitics, and applies the published rules.
The released layouts include local same-net metal patches to pass the
OpenROAD checks where the original valid candidates needed them. See the
[upstream notices](licenses/) and [checkpoint digests](checkpoints/manifest.json).

## Model results

Three models each made three attempts without Skills. All nine submitted
valid results within seven minutes. The highest score was 77.5 out of 100.
A separate timed reference completed both allowed replays and scored 100
in 182 seconds.

[Individual scores](../../results/jpeg-open-2.json)
