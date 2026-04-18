from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import duckdb

from common import MANIFEST_PATH, ROOT, dump_json, load_json, quote_ident, timestamp


def stable_row_hash(connection: duckdb.DuckDBPyConnection, relation_sql: str, columns: list[str]) -> str:
    order_clause = ", ".join(quote_ident(column) for column in columns)
    rows = connection.execute(f"select * from {relation_sql} order by {order_clause}").fetchall()
    payload = json.dumps(rows, default=str, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def snapshot_models(database_path: Path) -> dict[str, object]:
    manifest = load_json(MANIFEST_PATH, default={}) or {}
    connection = duckdb.connect(str(database_path))
    models: dict[str, object] = {}

    for unique_id, node in manifest.get("nodes", {}).items():
        if node.get("resource_type") != "model":
            continue

        schema = node.get("schema", "main")
        alias = node.get("alias", node.get("name"))
        table_rows = connection.execute(
            """
            select column_name, data_type
            from information_schema.columns
            where table_schema = ? and table_name = ?
            order by ordinal_position
            """,
            [schema, alias],
        ).fetchall()

        if not table_rows:
            continue

        columns = [column_name for column_name, _ in table_rows]
        relation_sql = f"{quote_ident(schema)}.{quote_ident(alias)}"
        row_count = connection.execute(f"select count(*) from {relation_sql}").fetchone()[0]
        checksum = stable_row_hash(connection, relation_sql, columns)
        models[node["name"]] = {
            "unique_id": unique_id,
            "schema": schema,
            "alias": alias,
            "row_count": row_count,
            "columns": [{"name": name, "type": dtype} for name, dtype in table_rows],
            "checksum": checksum,
        }

    return {
        "captured_at": timestamp(),
        "database_path": str(database_path.relative_to(ROOT)),
        "models": models,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default="target/warehouse/transaction_audit.duckdb")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    payload = snapshot_models(ROOT / args.database)
    dump_json(ROOT / args.output, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

