# R2.05: Fransen backlog experiment

The experiment uses 200 AGVs, 3,000 tasks released at time zero and a 500-step horizon. Three OD pairings (`dispersed`, `intermediate`, `shared`) are evaluated with seeds 1001–1005, giving 15 trials. Task arrival rate is not used in this backlog configuration.

## Commands

```bash
python -m experiments.revision.R2_05_scalability.run_fransen_backlog --all --dry-run --output outputs/fransen_plan
python -m experiments.revision.R2_05_scalability.run_fransen_backlog --all --output outputs/fransen_results
python -m experiments.revision.R2_05_scalability.run_fransen_backlog --level shared --seed 1001 --output outputs/fransen_shared_s1001
python -m experiments.revision.R2_05_scalability.analyze --input outputs/fransen_results
```

`--dry-run` prepares inputs without launching workers. Use `--resume` with the same condition selection and source identity to continue an existing output directory.

## Inputs and measurements

Each block of eight tasks uses every origin and destination once, with the selected OD pairing. There are 375 such blocks. Within a seed, the condition comparison matches release times, origin order, destination marginals, distance labels and initial AGV positions. Static OD overlap characterizes the supplied pairings; observed traffic and operational metrics are reported separately.

Throughput is completed tasks divided by 500. `completion_fraction` uses all 3,000 supplied tasks as denominator; `source_success_percent` uses completed plus active tasks. These two measures have different meanings. Waiting time, flow time, queue length and timing measures follow the recorder definitions. Statistical comparisons use the five independent seeds.

Full-run entry points require baseline-validation records matching the runtime (`validation/baseline_gate.json`). The Fransen entry additionally checks `fransen_backlog_reference.json`. Saved-result analysis is independent of these full-run prerequisites.
