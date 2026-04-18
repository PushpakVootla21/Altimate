from __future__ import annotations

import json
import sys
from pathlib import Path


def line(width: int = 92) -> str:
    return "+" + "-" * (width - 2) + "+"


def cell(label: str, value: str, width: int = 92) -> str:
    content = f"| {label:<20} | {value}"
    return content[: width - 1].ljust(width - 1) + "|"


def render_list(title: str, items: list[str], width: int = 92) -> list[str]:
    rows = [cell(title, items[0] if items else "none", width)]
    for item in items[1:]:
        rows.append(cell("", item, width))
    return rows


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/report.py target/normalized_audit.json")

    payload = json.loads(Path(sys.argv[1]).read_text())
    scores = payload["scores"]
    verdict = payload["verdict"]
    warnings = [item["message"] for item in verdict.get("warnings", [])]
    blocking = [item["message"] for item in verdict.get("blocking_failures", [])]
    blast_radius = []
    for root, impacted in payload.get("model_impact", {}).items():
        blast_radius.append(f"{root} -> {', '.join(impacted) if impacted else 'none'}")
    runtime_deltas = [
        f"{item['model']}: {item['baseline']}s -> {item['current']}s (+{item['percent_change']}%)"
        for item in payload.get("runtime_regressions", [])
    ]
    column_impact = [
        f"{item['source']} -> {', '.join(item['breaks'])}"
        for item in payload.get("column_impact", [])
    ]

    rows = [
        line(),
        cell("REPO GRADE DASHBOARD", "", 92),
        line(),
        cell("Verdict", verdict["label"]),
        cell("Audit Mode", payload["mode"]),
        cell("Repo Grade", f"{scores['repo_grade']}/10"),
        cell("Code Quality", f"{scores['code_quality']}/10"),
        cell("Action Rigor", f"{scores['action_rigor']}/10"),
        cell("Idempotency", payload["idempotency"].get("label", "🟡 Not Verified")),
        line(),
    ]
    rows.extend(render_list("Changed Models", payload.get("changed_models", [])))
    rows.append(line())
    rows.extend(render_list("Warnings", warnings or ["none"]))
    rows.append(line())
    rows.extend(render_list("Blocking Issues", blocking or ["none"]))
    rows.append(line())
    rows.extend(render_list("Blast Radius", blast_radius or ["none"]))
    rows.append(line())
    rows.extend(render_list("Runtime Delta", runtime_deltas or ["none"]))
    rows.append(line())
    rows.extend(render_list("Column Impact", column_impact or ["none"]))
    rows.append(line())

    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

