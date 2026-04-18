from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TARGET_DIR = ROOT / "target"
WAREHOUSE_DIR = TARGET_DIR / "warehouse"
MANIFEST_PATH = TARGET_DIR / "manifest.json"
RUN_RESULTS_PATH = TARGET_DIR / "run_results.json"
BUILD_STATUS_PATH = TARGET_DIR / "build_status.json"
RUNTIME_CURRENT_PATH = TARGET_DIR / "runtime_current.json"
AUDIT_OUTPUT_PATH = TARGET_DIR / "normalized_audit.json"
RECEIPT_PATH = TARGET_DIR / "transaction_receipt.md"
IDEMPOTENCY_PATH = TARGET_DIR / "idempotency.json"
BASELINE_PATH = ROOT / "baselines" / "runtime_baseline.json"
PROJECT_NAME = "transaction_audit_demo"


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path, default: Any | None = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text())


def dump_json(path: Path, payload: Any) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def run(
    cmd: list[str],
    *,
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    result = subprocess.run(
        cmd,
        cwd=cwd,
        env=merged_env,
        check=check,
        capture_output=True,
        text=True,
    )
    return result


def dbt_bin() -> str:
    candidates = [ROOT / ".venv" / "bin" / "dbt"]
    override = os.environ.get("DBT_BIN")
    if override:
        return override
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return "dbt"


def dbt_command(*args: str) -> list[str]:
    return [
        dbt_bin(),
        *args,
        "--project-dir",
        str(ROOT),
        "--profiles-dir",
        os.environ.get("DBT_PROFILES_DIR", str(ROOT)),
    ]


def git_command(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["git", *args], check=check)


def quote_ident(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'

