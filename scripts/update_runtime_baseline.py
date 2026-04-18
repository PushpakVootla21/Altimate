from __future__ import annotations

from common import BASELINE_PATH, PROJECT_NAME, RUNTIME_CURRENT_PATH, dump_json, load_json, timestamp


def main() -> int:
    current = load_json(RUNTIME_CURRENT_PATH, default={}) or {}
    payload = {
        "version": 1,
        "project": PROJECT_NAME,
        "captured_at": timestamp(),
        "models": current.get("models", {}),
    }
    dump_json(BASELINE_PATH, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
