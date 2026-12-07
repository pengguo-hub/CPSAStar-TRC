# Repository checks

Repository-level tools check Python compilation, module imports, source-file identities, figure readability and numerical consistency of the supplied results. Run `python -m scripts.validate`, `python scripts/validate_figures.py` and `python scripts/audit_statistics.py` from the repository root. These commands do not launch full experiments.

Environment and machine-readable outputs describe the checks performed. Experiment-specific package verifiers check the files listed in their manifests.
