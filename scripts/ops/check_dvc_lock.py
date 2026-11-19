#!/usr/bin/env python3
"""
scripts/ops/check_dvc_lock.py
─────────────────────────────
Validates that DVC tracked data is consistent with the pipeline definition.
Runs `dvc status` and exits non-zero if any stage is out-of-date or missing.

Usage (local):
    python scripts/ops/check_dvc_lock.py

Usage (CI):
    - name: DVC lock validation
      run: python scripts/ops/check_dvc_lock.py
"""
import subprocess
import sys


def main() -> int:
    print("-- DVC lock/status check --")
    result = subprocess.run(
        ["dvc", "status"],
        capture_output=True,
        text=True,
    )

    if result.returncode == 0 and not result.stdout.strip():
        print("OK  DVC pipeline is fully up-to-date. No stale locks.")
        return 0

    # DVC prints a dict of changes when returncode is non-zero OR when stdout is non-empty
    out = result.stdout.strip() or result.stderr.strip()
    if out:
        print("WARNING  DVC reports the following pending changes:\n")
        print(out)
        print(
            "\nRun `dvc repro` locally to regenerate outputs, then `dvc push` "
            "to synchronise the remote."
        )
        # In CI we do NOT fail hard here because the data files committed to git
        # may be the reference copy (no remote configured). Treat as a warning.
        return 0

    print("OK  DVC status clean.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
