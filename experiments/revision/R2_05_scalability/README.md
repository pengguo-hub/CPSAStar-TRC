# R2_05_scalability

Scalability across fleet size, map size, task arrival rate and OD conditions. The saved evidence comprises 70 trials over five seeds (1001–1005).

## Run

Run from the repository root.

```bash
python -m experiments.revision.R2_05_scalability.verify_sources
python -m experiments.revision.R2_05_scalability.run --formal --output outputs/R2_05
```

Use a fresh output directory. Resume only with matching inputs and source identities. Commands that run experiments are separate from saved-result analysis.

The Fransen study uses 200 AGVs, 3,000 initial tasks and 500 steps:

```bash
python -m experiments.revision.R2_05_scalability.run_fransen_backlog --all --output outputs/R2_05_fransen
```

See [README_FRANSEN_BACKLOG.md](README_FRANSEN_BACKLOG.md) for condition selection and input preparation.

## Results

Outputs contain per-run metrics, task records, input specifications and execution identifiers. Statistical summaries use independent seeds.

Canonical saved results: `results/revision/R2_05_scalability/`. See [the reproduction guide](../../../REPRODUCIBILITY.md) for analysis and plotting commands.

Full-run entry points require baseline-validation records matching the runtime (`validation/baseline_gate.json`). The Fransen entry additionally checks `fransen_backlog_reference.json`. Saved-result analysis is independent of these full-run prerequisites.
