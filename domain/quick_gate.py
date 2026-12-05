"""The pre-command hook's fast path: is this shell command gated at all? Reads only the gates'
patterns (modules/*/actions.yaml), not the model, so ordinary commands pass in a few milliseconds.

Exit code 0: gated (or unsure), load the model; 1: not gated, let it run.
"""
import json
import re
import sys
from pathlib import Path

import yaml

MODULES_DIR = Path(__file__).resolve().parent / "modules"


def quick_patterns(modules_dir: Path = MODULES_DIR) -> list[re.Pattern]:
    out = []
    for path in sorted(Path(modules_dir).glob("*/actions.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for action in doc.get("Action") or []:
            out += [re.compile(g["pattern"]) for g in (action.get("gates") or []) if g.get("pattern")]
    return out


def main() -> int:
    try:
        command = (json.loads(sys.stdin.read() or "{}").get("tool_input") or {}).get("command", "")
        return 0 if any(p.search(command) for p in quick_patterns()) else 1
    except Exception:  # unsure: let the full model decide (and refuse if it is broken)
        return 0


if __name__ == "__main__":
    sys.exit(main())
