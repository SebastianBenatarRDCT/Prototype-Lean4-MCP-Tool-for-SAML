"""Run a JSON tool-call export produced by server.py."""

import json
import sys
from pathlib import Path

from engine import check_compliance


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python run_export.py check-compliance.json")
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if payload.get("tool") != "check_compliance":
        raise SystemExit("unsupported exported tool")
    result = check_compliance(**payload["arguments"])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
