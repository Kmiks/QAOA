"""Shared output locations for standalone and versioned pipeline runs."""

import os
from pathlib import Path


_run_dir = os.environ.get("QAOA_RUN_DIR")
if _run_dir:
    RUN_DIR = Path(_run_dir)
    OUTPUT_DIR = RUN_DIR / "outputs"
    FIGURES_DIR = RUN_DIR / "figures"
else:
    RUN_DIR = None
    OUTPUT_DIR = Path("outputs")
    FIGURES_DIR = Path("figures")

RUN_ID = os.environ.get("QAOA_RUN_ID") or (RUN_DIR.name if RUN_DIR else "legacy")
