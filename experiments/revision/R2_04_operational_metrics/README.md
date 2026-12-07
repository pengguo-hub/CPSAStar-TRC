# R2_04_operational_metrics

Operational metrics under paired OD workloads. Full and Control share inputs; the study reports throughput, waiting time, flow time and queue length.

## Run

Run from the repository root.

```bash
python -m experiments.revision.R2_04_operational_metrics.verify_sources
python -m experiments.revision.R2_04_operational_metrics.run --formal --suite all --seeds 5 --seed-start 39 --output outputs/R2_04
```

Use a fresh output directory. Resume only with matching inputs and source identities. Commands that run experiments are separate from saved-result analysis.

## Results

Outputs contain per-run metrics, task records, input specifications and execution identifiers. Statistical summaries use independent seeds.

Canonical saved results: `results/revision/R2_04_operational_metrics/`. See [the reproduction guide](../../../REPRODUCIBILITY.md) for analysis and plotting commands.
