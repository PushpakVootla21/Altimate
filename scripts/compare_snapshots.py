from __future__ import annotations

import argparse
from pathlib import Path

from common import IDEMPOTENCY_PATH, ROOT, dump_json, load_json, timestamp


def compare_snapshots(first_path: Path, second_path: Path) -> dict[str, object]:
    first = load_json(first_path, default={}) or {}
    second = load_json(second_path, default={}) or {}
    first_models = first.get("models", {})
    second_models = second.get("models", {})
    differences = []

    for model_name in sorted(set(first_models) | set(second_models)):
        lhs = first_models.get(model_name)
        rhs = second_models.get(model_name)
        if lhs != rhs:
            differences.append(
                {
                    "model": model_name,
                    "before": lhs,
                    "after": rhs,
                }
            )

    status = "pass" if not differences else "fail"
    payload = {
        "captured_at": timestamp(),
        "status": status,
        "label": "🟢 Clean Transaction" if status == "pass" else "🔴 Dirty Transaction",
        "differences": differences,
        "first_snapshot": str(first_path.relative_to(ROOT)),
        "second_snapshot": str(second_path.relative_to(ROOT)),
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--first", required=True)
    parser.add_argument("--second", required=True)
    parser.add_argument("--output", default=str(IDEMPOTENCY_PATH.relative_to(ROOT)))
    args = parser.parse_args()

    payload = compare_snapshots(ROOT / args.first, ROOT / args.second)
    dump_json(ROOT / args.output, payload)
    return 0 if payload["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

