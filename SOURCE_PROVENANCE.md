# Source and result organization

This repository accompanies manuscript TRC-26-01887. Implementation code, experiment inputs and saved results are organized by study.

- `src/original_paper/experiment/`: original-paper implementation and comparison methods.
- `experiments/revision/`: revision experiment implementations and configurations.
- `results/`: supplied experimental measurements and supporting inputs.
- `provenance/source_archives/`: supporting source and result packages.
- `provenance/experiment_records/` and `provenance/R2_04/`: reference implementations and execution-related source records.

Package manifests identify the files distributed in this repository. Result-level source hashes identify the code used for the recorded runs; those identities are distinct from package-file hashes. Canonical result locations are listed in `RESULTS_MANIFEST.csv`. Duplicate copies in supporting packages do not constitute additional experimental repetitions.
