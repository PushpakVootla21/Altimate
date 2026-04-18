from __future__ import annotations

import sys
from pathlib import Path

from common import (
    BUILD_STATUS_PATH,
    MANIFEST_PATH,
    PROJECT_NAME,
    ROOT,
    RUNTIME_CURRENT_PATH,
    WAREHOUSE_DIR,
    dbt_command,
    dump_json,
    ensure_dir,
    load_json,
    run,
    timestamp,
)


def collect_runtime_metrics() -> None:
    manifest = load_json(MANIFEST_PATH, default={}) or {}
    run_results = load_json(Path(ROOT / "target" / "run_results.json"), default={}) or {}
    nodes = manifest.get("nodes", {})
    runtimes: dict[str, dict[str, object]] = {}

    for result in run_results.get("results", []):
        unique_id = result.get("unique_id")
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model":
            continue
        runtimes[node["name"]] = {
            "unique_id": unique_id,
            "path": node.get("original_file_path"),
            "status": result.get("status"),
            "execution_time": round(float(result.get("execution_time", 0.0)), 6),
        }

    payload = {
        "captured_at": timestamp(),
        "project": PROJECT_NAME,
        "models": runtimes,
    }
    dump_json(RUNTIME_CURRENT_PATH, payload)


def main() -> int:
    ensure_dir(WAREHOUSE_DIR)

    status = {
        "captured_at": timestamp(),
        "parse_ok": False,
        "seed_ok": False,
        "build_ok": False,
        "docs_ok": False,
        "failed_stage": None,
        "commands": [],
    }
    dump_json(BUILD_STATUS_PATH, status)

    stages = [
        ("parse", dbt_command("parse")),
        ("seed", dbt_command("seed")),
        ("build", dbt_command("build")),
        ("docs", dbt_command("docs", "generate")),
    ]

    for stage_name, command in stages:
        try:
            result = run(command)
            status[f"{stage_name}_ok"] = True
            status["commands"].append(
                {
                    "stage": stage_name,
                    "command": " ".join(command),
                    "exit_code": result.returncode,
                    "stdout": result.stdout[-4000:],
                    "stderr": result.stderr[-4000:],
                }
            )
            dump_json(BUILD_STATUS_PATH, status)
        except Exception as exc:  # noqa: BLE001
            stdout = getattr(exc, "stdout", "")
            stderr = getattr(exc, "stderr", "")
            return_code = getattr(exc, "returncode", 1)
            status["failed_stage"] = stage_name
            status["commands"].append(
                {
                    "stage": stage_name,
                    "command": " ".join(command),
                    "exit_code": return_code,
                    "stdout": str(stdout)[-4000:],
                    "stderr": str(stderr)[-4000:],
                }
            )
            dump_json(BUILD_STATUS_PATH, status)
            collect_runtime_metrics()
            raise

    collect_runtime_metrics()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(str(exc), file=sys.stderr)
        raise

