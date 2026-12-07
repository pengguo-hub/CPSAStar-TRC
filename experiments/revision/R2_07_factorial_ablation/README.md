# R2_07_factorial_ablation

A factorial study of Gaussian smoothing (S), look-ahead (L), priority adjustment (P) and rollback (R). The supplied evidence comprises 240 rows for seeds 42–46.

## Run

Run from the repository root.

```bash
python -m experiments.revision.R2_07_factorial_ablation.verify_sources
python -m experiments.revision.R2_07_factorial_ablation.run --formal --seeds 5 --seed-start 42 --output outputs/R2_07
```

Use a fresh output directory. Resume only with matching inputs and source identities. Commands that run experiments are separate from saved-result analysis.

To prepare the small validation design without launching experiment workers:

```bash
python -m experiments.revision.R2_07_factorial_ablation.run --smoke --dry-run --output outputs/R2_07_plan
```

The default full configuration uses 30 seeds; choose the seed options explicitly when reproducing the supplied subset.

## Results

Outputs contain per-run metrics, task records, input specifications and execution identifiers. Statistical summaries use independent seeds.

Canonical saved results: `results/revision/R2_07_factorial_ablation/`. See [the reproduction guide](../../../REPRODUCIBILITY.md) for analysis and plotting commands.
