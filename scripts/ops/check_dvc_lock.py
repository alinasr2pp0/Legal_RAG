#!/usr/bin/env python3
"""
scripts/ops/check_dvc_lock.py
─────────────────────────────
Validates that DVC tracked data is consistent with the pipeline definition.

Runs `dvc status --json` and exits non-zero when a present dependency/output
has actually changed (modified / deleted / new). Paths reported as "missing"
are tolerated: a fresh git checkout without `dvc pull` legitimately has no
data files yet, and that must not fail lint/CI.

Usage (local):
    python scripts/ops/check_dvc_lock.py

Usage (CI):
    - name: DVC lock validation
      run: python scripts/ops/check_dvc_lock.py
"""
import json
import subprocess
import sys
from pathlib import Path

# "missing" means the data was never pulled here; it is not evidence of drift.
_IGNORED_STATUSES = {"missing"}


def main() -> int:
    print("-- DVC lock/status check --")
    if not Path("dvc.lock").is_file():
        print("FAIL  dvc.lock is missing: the pipeline has never been locked.")
        return 1

    try:
        result = subprocess.run(
            [sys.executable, "-m", "dvc", "status", "--json"],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        print("FAIL  DVC is not installed in this environment.")
        return 1

    if result.returncode != 0:
        print("FAIL  `dvc status` could not run:\n")
        print((result.stdout + result.stderr).strip())
        return 1

    raw = result.stdout.strip() or "{}"
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print("FAIL  could not parse `dvc status --json` output:\n")
        print(raw)
        return 1

    problems: dict[str, str] = {}
    missing: list[str] = []
    for stage, changes in payload.items():
        # One dvc version returns {stage: {"changed deps": ...}}, another
        # returns {stage: [{"changed deps": ...}, ...]}; accept both.
        entries = changes if isinstance(changes, list) else [changes]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for kind in ("changed deps", "changed outs"):
                for path, status in (entry.get(kind) or {}).items():
                    if status in _IGNORED_STATUSES:
                        missing.append(f"{stage}: {path}")
                    else:
                        problems[f"{stage}: {path}"] = str(status)

    if missing:
        print(
            f"WARN  {len(missing)} tracked path(s) are not present locally "
            "(run `dvc pull` to check them)."
        )

    if problems:
        print("FAIL  DVC reports out-of-date data (lockfile would change):\n")
        for path, status in sorted(problems.items()):
            print(f"  {status:<12} {path}")
        print(
            "\nRun `dvc repro` locally to regenerate outputs, then `dvc push` "
            "to synchronise the remote and commit the new dvc.lock."
        )
        return 1

    print("OK  DVC pipeline is up-to-date (no changed deps/outs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
