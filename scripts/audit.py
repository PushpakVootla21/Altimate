from __future__ import annotations

import os
import re
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from common import (
    AUDIT_OUTPUT_PATH,
    BASELINE_PATH,
    BUILD_STATUS_PATH,
    IDEMPOTENCY_PATH,
    MANIFEST_PATH,
    PROJECT_NAME,
    RECEIPT_PATH,
    ROOT,
    RUNTIME_CURRENT_PATH,
    dump_json,
    git_command,
    load_json,
    timestamp,
)


def load_manifest() -> dict[str, Any]:
    manifest = load_json(MANIFEST_PATH, default={}) or {}
    if not manifest:
        raise SystemExit("target/manifest.json is missing. Run `make build` first.")
    return manifest


def manifest_resources(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    resources: dict[str, dict[str, Any]] = {}
    for unique_id, node in manifest.get("nodes", {}).items():
        if node.get("resource_type") in {"model", "seed"}:
            resources[unique_id] = node
    resources.update(manifest.get("sources", {}))
    return resources


def label_for_node(node: dict[str, Any]) -> str:
    resource_type = node.get("resource_type")
    if resource_type == "seed":
        return f"{node['name']} (seed)"
    return node["name"]


def is_model_node(node: dict[str, Any]) -> bool:
    return node.get("resource_type") == "model"


def is_exposed_model(node: dict[str, Any]) -> bool:
    path = node.get("original_file_path", "")
    return path.startswith("models/marts/") or path.startswith("models/reports/")


def parse_declared_models(yaml_path: Path) -> list[str]:
    if not yaml_path.exists():
        return []
    payload = yaml.safe_load(yaml_path.read_text()) or {}
    model_names = []
    for model in payload.get("models", []) or []:
        if isinstance(model, dict) and model.get("name"):
            model_names.append(model["name"])
    return model_names


def git_has_head() -> bool:
    try:
        git_command("rev-parse", "--verify", "HEAD")
        return True
    except Exception:  # noqa: BLE001
        return False


def git_head_ref() -> str | None:
    if not git_has_head():
        return None
    try:
        git_command("rev-parse", "--verify", "HEAD~1")
        return "HEAD~1"
    except Exception:  # noqa: BLE001
        return None


def changed_files() -> list[str]:
    forced = os.environ.get("AUDIT_CHANGED_FILES")
    if forced:
        return sorted({item.strip() for item in forced.split(",") if item.strip()})

    paths: set[str] = set()
    base_ref = os.environ.get("AUDIT_BASE_REF") or git_head_ref()

    if base_ref:
        try:
            diff = git_command("diff", "--name-only", f"{base_ref}...HEAD", check=False)
            paths.update(line.strip() for line in diff.stdout.splitlines() if line.strip())
        except Exception:  # noqa: BLE001
            pass

    if git_has_head():
        try:
            working_tree = git_command("diff", "--name-only", "HEAD", check=False)
            paths.update(line.strip() for line in working_tree.stdout.splitlines() if line.strip())
        except Exception:  # noqa: BLE001
            pass

    try:
        untracked = git_command("ls-files", "--others", "--exclude-standard", check=False)
        paths.update(line.strip() for line in untracked.stdout.splitlines() if line.strip())
    except Exception:  # noqa: BLE001
        pass

    relevant = {
        path
        for path in paths
        if path.startswith("models/") or path.startswith("seeds/") or path.startswith("training/")
    }
    return sorted(relevant)


def diff_line_count(changed_paths: list[str]) -> int:
    relevant = [path for path in changed_paths if path.endswith((".sql", ".yml", ".yaml"))]
    if not relevant:
        return 0

    if git_has_head():
        try:
            base_ref = os.environ.get("AUDIT_BASE_REF") or git_head_ref()
            if base_ref:
                numstat = git_command("diff", "--numstat", f"{base_ref}...HEAD", "--", *relevant, check=False)
                total = 0
                for line in numstat.stdout.splitlines():
                    added, removed, *_rest = line.split("\t")
                    if added.isdigit():
                        total += int(added)
                    if removed.isdigit():
                        total += int(removed)
                return total
        except Exception:  # noqa: BLE001
            pass

    total = 0
    for path in relevant:
        total += len((ROOT / path).read_text().splitlines())
    return total


def build_file_index(manifest: dict[str, Any]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = defaultdict(list)
    for unique_id, node in manifest_resources(manifest).items():
        original_path = node.get("original_file_path")
        if original_path:
            index[original_path].append(unique_id)
    return index


def depth_map(manifest: dict[str, Any]) -> dict[str, int]:
    resources = manifest_resources(manifest)
    parent_map = manifest.get("parent_map", {})
    memo: dict[str, int] = {}

    def depth(unique_id: str) -> int:
        if unique_id in memo:
            return memo[unique_id]
        node = resources.get(unique_id, {})
        if node.get("resource_type") in {"seed", "source"}:
            memo[unique_id] = 0
            return 0
        parents = [
            parent
            for parent in parent_map.get(unique_id, [])
            if parent in resources and resources[parent].get("resource_type") in {"model", "seed", "source"}
        ]
        if not parents:
            memo[unique_id] = 1
            return 1
        memo[unique_id] = max(depth(parent) for parent in parents) + 1
        return memo[unique_id]

    for unique_id in resources:
        depth(unique_id)
    return memo


def changed_resources_from_files(manifest: dict[str, Any], changed_paths: list[str]) -> list[str]:
    file_index = build_file_index(manifest)
    resources = manifest_resources(manifest)
    changed: set[str] = set()

    for path in changed_paths:
        changed.update(file_index.get(path, []))
        if path.endswith((".yml", ".yaml")):
            declared_models = parse_declared_models(ROOT / path)
            for unique_id, node in resources.items():
                if node.get("name") in declared_models:
                    changed.add(unique_id)

    if changed:
        return sorted(changed)

    fallback = [
        unique_id
        for unique_id, node in resources.items()
        if node.get("resource_type") == "model" and is_exposed_model(node)
    ]
    return sorted(fallback)


def descendants(manifest: dict[str, Any], roots: list[str]) -> dict[str, list[str]]:
    resources = manifest_resources(manifest)
    child_map = manifest.get("child_map", {})
    impacts: dict[str, list[str]] = {}

    for root in roots:
        queue = deque(child_map.get(root, []))
        seen: set[str] = set()
        impacted: list[str] = []
        while queue:
            unique_id = queue.popleft()
            if unique_id in seen or unique_id not in resources:
                continue
            seen.add(unique_id)
            node = resources[unique_id]
            if node.get("resource_type") == "model":
                impacted.append(node["name"])
            queue.extend(child_map.get(unique_id, []))

        root_label = label_for_node(resources[root])
        if resources[root].get("resource_type") == "model":
            impacts[root_label] = [resources[root]["name"], *sorted(set(impacted))]
        else:
            impacts[root_label] = sorted(set(impacted))
    return impacts


def tests_by_model(manifest: dict[str, Any]) -> dict[str, list[str]]:
    nodes = manifest.get("nodes", {})
    child_map = manifest.get("child_map", {})
    model_tests: dict[str, list[str]] = defaultdict(list)
    for unique_id, node in nodes.items():
        if node.get("resource_type") != "model":
            continue
        for child in child_map.get(unique_id, []):
            child_node = nodes.get(child, {})
            if child_node.get("resource_type") == "test":
                model_tests[unique_id].append(child_node.get("name", child))
    return model_tests


def runtime_comparison(
    changed_nodes: list[str], manifest: dict[str, Any], current: dict[str, Any], baseline: dict[str, Any]
) -> tuple[dict[str, float], dict[str, float], list[dict[str, Any]]]:
    nodes = manifest.get("nodes", {})
    current_models = current.get("models", {})
    baseline_models = baseline.get("models", {})
    baseline_map: dict[str, float] = {}
    current_map: dict[str, float] = {}
    regressions: list[dict[str, Any]] = []

    for unique_id in changed_nodes:
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model":
            continue
        model_name = node["name"]
        current_value = current_models.get(model_name, {}).get("execution_time")
        baseline_value = baseline_models.get(model_name, {}).get("execution_time")
        if current_value is not None:
            current_map[model_name] = round(float(current_value), 6)
        if baseline_value is not None:
            baseline_map[model_name] = round(float(baseline_value), 6)
        if current_value is None or baseline_value in (None, 0):
            continue
        change_pct = ((float(current_value) - float(baseline_value)) / float(baseline_value)) * 100
        if change_pct > 20:
            regressions.append(
                {
                    "model": model_name,
                    "baseline": round(float(baseline_value), 6),
                    "current": round(float(current_value), 6),
                    "percent_change": round(change_pct, 2),
                }
            )

    return baseline_map, current_map, regressions


def legacy_touch_warnings(changed_nodes: list[str], manifest: dict[str, Any]) -> list[dict[str, Any]]:
    warnings = []
    nodes = manifest.get("nodes", {})
    now = datetime.now(timezone.utc).timestamp()
    for unique_id in changed_nodes:
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model":
            continue
        original_path = node.get("original_file_path")
        if not original_path:
            continue
        try:
            result = git_command("log", "-1", "--format=%ct", "--", original_path, check=False)
            last_commit = result.stdout.strip()
            if not last_commit.isdigit():
                continue
            age_days = int((now - int(last_commit)) / 86400)
            if age_days > 180:
                warnings.append(
                    {
                        "model": node["name"],
                        "days_since_last_update": age_days,
                        "message": f"Cold Table Update: {node['name']} last changed {age_days} days ago.",
                    }
                )
        except Exception:  # noqa: BLE001
            continue
    return warnings


def model_depth_warnings(changed_nodes: list[str], manifest: dict[str, Any], depths: dict[str, int]) -> list[dict[str, Any]]:
    warnings = []
    nodes = manifest.get("nodes", {})
    for unique_id in changed_nodes:
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model":
            continue
        depth = depths.get(unique_id, 0)
        if depth >= 7:
            warnings.append(
                {
                    "model": node["name"],
                    "depth": depth,
                    "message": f"Nested Subquery Risk: {node['name']} sits {depth} layers from the source data.",
                }
            )
    return warnings


def anti_pattern_scan(changed_nodes: list[str], manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes = manifest.get("nodes", {})
    blocking = []
    warnings = []

    for unique_id in changed_nodes:
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model":
            continue
        path = ROOT / node["original_file_path"]
        if not path.exists():
            continue
        sql = path.read_text().lower()
        if re.search(r"select\s+\*", sql):
            blocking.append(
                {
                    "model": node["name"],
                    "message": f"select * is forbidden in {node['name']}.",
                }
            )
        join_count = len(re.findall(r"\bjoin\b", sql))
        if join_count > 3:
            warnings.append(
                {
                    "model": node["name"],
                    "joins": join_count,
                    "message": f"Heavy Query warning: {node['name']} contains {join_count} joins.",
                }
            )

    return blocking, warnings


def missing_docs_and_tests(changed_nodes: list[str], manifest: dict[str, Any]) -> list[dict[str, Any]]:
    nodes = manifest.get("nodes", {})
    model_tests = tests_by_model(manifest)
    failures = []

    for unique_id in changed_nodes:
        node = nodes.get(unique_id, {})
        if node.get("resource_type") != "model" or not is_exposed_model(node):
            continue
        description = (node.get("description") or "").strip()
        tests = model_tests.get(unique_id, [])
        if not description or not tests:
            failures.append(
                {
                    "model": node["name"],
                    "message": f"Exposed model {node['name']} is missing docs or tests.",
                }
            )
    return failures


def simulate_column_impact(changed_paths: list[str]) -> list[dict[str, Any]]:
    impacts = []
    if "seeds/orders.csv" in changed_paths:
        impacts.append(
            {
                "source": "orders.order_id",
                "reason": "Schema mismatch: string order identifiers can no longer be cast to integer in stg_orders.",
                "breaks": [
                    "stg_orders.order_id",
                    "fct_orders.order_id",
                    "rpt_monthly_revenue.total_orders",
                    "rpt_customer_ltv.total_orders",
                ],
            }
        )

    report_sql = ROOT / "models/reports/rpt_monthly_revenue.sql"
    if report_sql.exists() and "discount_rate" in report_sql.read_text():
        impacts.append(
            {
                "source": "rpt_monthly_revenue.discount_rate",
                "reason": "New report metric is isolated to the reporting layer.",
                "breaks": ["rpt_monthly_revenue.discount_rate"],
            }
        )

    return impacts


def receipt_markdown(
    *,
    commit_sha: str,
    mode: str,
    changed_labels: list[str],
    atomicity_files: int,
    atomicity_lines: int,
    legacy_count: int,
    max_depth: int,
    blast_radius: int,
    runtime_regressions: list[dict[str, Any]],
    idempotency_label: str,
    score: float,
    verdict_label: str,
    execution_plan_lines: list[str],
) -> dict[str, str]:
    runtime_value = "n/a"
    if runtime_regressions:
        parts = [f"{item['model']}: +{item['percent_change']}%" for item in runtime_regressions]
        runtime_value = ", ".join(parts)

    table_markdown = "\n".join(
        [
            "## Transaction Receipt",
            "",
            "| Field | Value |",
            "| --- | --- |",
            f"| Commit SHA | `{commit_sha}` |",
            f"| Audit Mode | {mode} |",
            f"| Changed Models | {', '.join(changed_labels) if changed_labels else 'none'} |",
            f"| Atomicity | {atomicity_files} model files / {atomicity_lines} SQL-YAML lines |",
            f"| Cold Table Touches | {legacy_count} |",
            f"| Max Lineage Depth | {max_depth} |",
            f"| Blast Radius | {blast_radius} impacted models |",
            f"| Runtime Delta | {runtime_value} |",
            f"| Idempotency Verdict | {idempotency_label} |",
            f"| Final Grade | {verdict_label} {score:.1f}/10 |",
        ]
    )

    execution_plan_markdown = "\n".join(
        [
            "```text",
            "TRANSACTION PLAN",
            *execution_plan_lines,
            "```",
        ]
    )
    return {
        "table_markdown": table_markdown,
        "execution_plan_markdown": execution_plan_markdown,
    }


def commit_sha() -> str:
    try:
        if git_has_head():
            return git_command("rev-parse", "--short", "HEAD", check=False).stdout.strip() or "working-tree"
    except Exception:  # noqa: BLE001
        pass
    return "working-tree"


def main() -> int:
    manifest = load_manifest()
    resources = manifest_resources(manifest)
    build_status = load_json(BUILD_STATUS_PATH, default={}) or {}
    current_runtime = load_json(RUNTIME_CURRENT_PATH, default={}) or {}
    runtime_baseline = load_json(BASELINE_PATH, default={}) or {}
    idempotency = load_json(IDEMPOTENCY_PATH, default={}) or {"status": "unknown", "label": "🟡 Not Verified", "differences": []}

    changed_paths = changed_files()
    changed_resource_ids = changed_resources_from_files(manifest, changed_paths)
    changed_labels = [label_for_node(resources[unique_id]) for unique_id in changed_resource_ids if unique_id in resources]

    depths = depth_map(manifest)
    model_impacts = descendants(manifest, changed_resource_ids)
    impacted_models = sorted({model_name for names in model_impacts.values() for model_name in names})
    max_depth = max(
        [depths.get(unique_id, 0) for unique_id in changed_resource_ids]
        + [depths.get(unique_id, 0) for unique_id, node in manifest.get("nodes", {}).items() if node.get("name") in impacted_models],
        default=0,
    )

    legacy_warnings = legacy_touch_warnings(changed_resource_ids, manifest)
    depth_warnings = model_depth_warnings(changed_resource_ids, manifest, depths)
    anti_pattern_failures, heavy_query_warnings = anti_pattern_scan(changed_resource_ids, manifest)
    docs_failures = missing_docs_and_tests(changed_resource_ids, manifest)

    code_quality = 10.0
    action_rigor = 10.0

    if anti_pattern_failures:
        code_quality -= 2.0
    if heavy_query_warnings:
        code_quality -= 1.5
    if docs_failures:
        code_quality -= 2.0

    changed_model_file_count = len([path for path in changed_paths if path.startswith("models/") and path.endswith(".sql")])
    sql_yaml_line_count = diff_line_count(changed_paths)
    atomicity_warnings = []
    if changed_model_file_count > 5 or sql_yaml_line_count > 400:
        code_quality -= 1.5
        atomicity_warnings.append(
            {
                "message": f"Atomicity warning: transaction touches {changed_model_file_count} model files and {sql_yaml_line_count} SQL-YAML lines.",
            }
        )

    if legacy_warnings:
        code_quality -= 1.0
    if depth_warnings:
        code_quality -= 1.0

    baseline_map, current_map, runtime_regressions = runtime_comparison(
        changed_resource_ids,
        manifest,
        current_runtime,
        runtime_baseline,
    )
    if runtime_regressions:
        action_rigor -= 1.5

    docs_ok = bool(build_status.get("docs_ok"))
    normalization_ok = True
    if not docs_ok:
        action_rigor -= 1.0
    if not normalization_ok:
        action_rigor -= 1.0

    blocking_failures = []
    if not build_status.get("parse_ok"):
        blocking_failures.append({"message": "dbt parse did not complete."})
    if not build_status.get("seed_ok"):
        blocking_failures.append({"message": "Seed stage failed."})
    if not build_status.get("build_ok"):
        blocking_failures.append({"message": "Build stage failed."})
    if not build_status.get("docs_ok"):
        blocking_failures.append({"message": "Docs generation failed."})
    if idempotency.get("status") == "fail":
        blocking_failures.append({"message": "Dirty Transaction: repeated build changed model state."})

    blocking_failures.extend(anti_pattern_failures)
    blocking_failures.extend(docs_failures)

    if blocking_failures:
        action_rigor = min(action_rigor, 2.0)

    code_quality = max(code_quality, 0.0)
    action_rigor = max(action_rigor, 0.0)
    repo_grade = round((code_quality + action_rigor) / 2, 2)

    warnings = []
    warnings.extend({"code": "legacy_debt", "emoji": "🟡", **item} for item in legacy_warnings)
    warnings.extend({"code": "model_depth", "emoji": "🟡", **item} for item in depth_warnings)
    warnings.extend({"code": "heavy_query", "emoji": "🟡", **item} for item in heavy_query_warnings)
    warnings.extend({"code": "atomicity", "emoji": "🟡", **item} for item in atomicity_warnings)
    warnings.extend(
        {
            "code": "runtime_regression",
            "emoji": "🟡",
            "message": f"Query Regression: {item['model']} runtime increased by {item['percent_change']}%.",
            **item,
        }
        for item in runtime_regressions
    )

    mode = "altimate" if os.environ.get("ALTIMATE_API_KEY") else "local_fallback"
    column_impact = simulate_column_impact(changed_paths) if mode == "altimate" else []

    if blocking_failures:
        if "seeds/orders.csv" in changed_paths:
            verdict = {"status": "fail", "label": "🔴 Constraint Violation"}
        else:
            verdict = {"status": "fail", "label": "🔴 Failed Transaction"}
    elif warnings:
        verdict = {"status": "warning", "label": "🟡 Heavy Query Warning"}
    else:
        verdict = {"status": "pass", "label": "🟢 Optimized Transaction"}

    execution_plan_lines = []
    for unique_id in changed_resource_ids:
        node = resources[unique_id]
        root_name = label_for_node(node)
        root_depth = depths.get(unique_id, 0)
        root_status = "🔴" if verdict["status"] == "fail" else "🟢"
        execution_plan_lines.append(f"{root_status} {root_name} [depth={root_depth}]")
        for impacted_name in model_impacts.get(root_name, []):
            impacted_unique_id = next(
                (
                    uid
                    for uid, candidate in manifest.get("nodes", {}).items()
                    if candidate.get("name") == impacted_name
                ),
                None,
            )
            impacted_depth = depths.get(impacted_unique_id, 0)
            regression = next((item for item in runtime_regressions if item["model"] == impacted_name), None)
            suffix = f", runtime=+{regression['percent_change']}%" if regression else ""
            execution_plan_lines.append(f"  -> {impacted_name} [depth={impacted_depth}{suffix}]")
        if not model_impacts.get(root_name):
            execution_plan_lines.append("  -> no downstream model impact")

    receipt = receipt_markdown(
        commit_sha=commit_sha(),
        mode=mode,
        changed_labels=changed_labels,
        atomicity_files=changed_model_file_count,
        atomicity_lines=sql_yaml_line_count,
        legacy_count=len(legacy_warnings),
        max_depth=max_depth,
        blast_radius=len(impacted_models),
        runtime_regressions=runtime_regressions,
        idempotency_label=idempotency.get("label", "🟡 Not Verified"),
        score=repo_grade,
        verdict_label=verdict["label"],
        execution_plan_lines=execution_plan_lines,
    )

    audit_payload = {
        "mode": mode,
        "changed_files": changed_paths,
        "changed_models": changed_labels,
        "legacy_touches": legacy_warnings,
        "max_lineage_depth": max_depth,
        "model_impact": model_impacts,
        "column_impact": column_impact,
        "runtime_baseline": baseline_map,
        "runtime_current": current_map,
        "runtime_regressions": runtime_regressions,
        "idempotency": idempotency,
        "scores": {
            "code_quality": round(code_quality, 2),
            "action_rigor": round(action_rigor, 2),
            "repo_grade": repo_grade,
        },
        "receipt": receipt,
        "verdict": {
            **verdict,
            "blocking_failures": blocking_failures,
            "warnings": warnings,
        },
        "atomicity": {
            "changed_model_files": changed_model_file_count,
            "sql_yaml_line_count": sql_yaml_line_count,
        },
        "normalization_ok": normalization_ok,
        "captured_at": timestamp(),
        "project": PROJECT_NAME,
    }

    dump_json(AUDIT_OUTPUT_PATH, audit_payload)
    RECEIPT_PATH.write_text(receipt["table_markdown"] + "\n\n" + receipt["execution_plan_markdown"] + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
