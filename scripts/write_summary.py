from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/write_summary.py target/normalized_audit.json")

    payload = json.loads(Path(sys.argv[1]).read_text())
    receipt = payload["receipt"]
    print(receipt["table_markdown"])
    print()
    print(receipt["execution_plan_markdown"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
