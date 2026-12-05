"""The domain model, wired into Claude Code's hooks (claude/settings.json).

  pre   PreToolUse(Bash): a shell command that performs a gated action runs only if `domain can`
        allows it, and only if its target has a catalog entry ("declare first").
  post  PostToolUse(Edit|Write): after a change to the model, validate it.
  stop  Stop: when the model requires something of a human that they have not been told yet, make
        the agent tell them, once, with the exact command.

Which commands are gated is data, not code: each Action lists its `gates`, a regular expression
for the shell commands that perform it, with an optional named group `target` matched against
an attribute of the entries (`target_by`, "id" by default). Example, in actions.yaml:

    gates:
      - {pattern: "\\bdeploy-app\\s+(?P<target>[\\w-]+)", target_by: slug}

Each hook takes the hook's JSON on stdin and prints the hook's JSON answer (or nothing: go ahead).
A hook protects against mistakes, not against a hostile agent: the agent can edit this file. The
hard locks stay the operating system's (permissions, sudoers, root-owned copies).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ontology import MODULES_DIR, Model, SchemaError, Verdict
from quick_gate import quick_patterns

STATE = Path(os.environ.get("DOMAIN_STATE", Path.home() / ".local/state/agent-domain-model/announced.json"))


def _value(entry, path: str):
    found = entry.id if path == "id" else entry.follow(path)
    return None if found is None or hasattr(found, "ref") else str(found)


def gates(model: Model, command: str) -> list[tuple[str | None, str | None, str | None]]:
    """(action, target, refusal) for each gated step of a shell command; a refusal when the target
    has no catalog entry to check against."""
    out = []
    actions = [a for a in model.catalog.instances if a.cls == "Action"]
    for action in actions:
        cls, _, only_id = (action.get("applies_to") or "").partition(":")
        for gate in action.get("gates") or []:
            for m in re.finditer(gate["pattern"], command):
                wanted = m.groupdict().get("target")
                if wanted is None:
                    out.append((action.id, only_id or None, None))
                    continue
                by = gate.get("target_by", "id")
                hits = [e for e in model.catalog.instances
                        if (not cls or model.schema.is_subclass(e.cls, cls)) and _value(e, by) == wanted]
                if hits:
                    out.append((action.id, hits[0].id, None))
                else:
                    out.append((None, None, f"no {cls or 'catalog'} entry has {by} = '{wanted}': write its entry "
                                            "first (status: planned), then run `domain` (declare, then create)"))
    return out


def explain(v: Verdict) -> str:
    what = f"{v.action.id} {v.target.id if v.target else ''}".strip()
    lines = [f"Refused by the domain model: {what}."]
    lines += [f"- [{f.rule}] {f.subject} — {f.message}" for f in v.blocking[:8]]
    if len(v.blocking) > 8:
        lines.append(f"- … and {len(v.blocking) - 8} more: domain can {what}")
    lines.append("Fix the cause (or the entry), then try again; do not go around the gate.")
    return "\n".join(lines)


def pre(model: Model, data: dict, **context) -> dict | None:
    command = (data.get("tool_input") or {}).get("command", "")
    for action, target, refusal in gates(model, command):
        if refusal is None:
            try:
                verdict = model.can(action, target, **context)
            except ValueError as e:
                refusal = f"Refused: {e}"
            else:
                if verdict.ok:
                    continue
                refusal = explain(verdict)
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": refusal}}
    return None


def post(model: Model, data: dict, **context) -> dict | None:
    path = Path((data.get("tool_input") or {}).get("file_path", "") or "/")
    domain_dir = MODULES_DIR.parent
    if path.suffix not in (".yaml", ".py") or domain_dir not in path.resolve().parents:
        return None
    report = model.validate(**context)
    if not report.errors:
        return None
    lines = [f"- [{f.rule}] {f.subject} — {f.message}" for f in report.errors[:10]]
    return {"decision": "block", "reason": "The model no longer validates (domain):\n" + "\n".join(lines)}


def stop(model: Model, data: dict, state: Path = STATE, **context) -> dict | None:
    if data.get("stop_hook_active"):
        return None  # the agent is already answering a previous block: never loop
    items = model.pending(**context)
    try:
        told = set(json.loads(state.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        told = set()
    new = [p for p in items if p.key not in told]
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(sorted(p.key for p in items)), encoding="utf-8")  # resolved ones drop out
    if not new:
        return None
    lines = []
    for p in new:
        where = f" (via {p.action.get('via')})" if p.action.get("via") else ""
        lines.append(f"- {p.action.get('label')}{where}: `{p.command or '(see domain actions --human)'}` "
                     f"— why: {p.why} ({', '.join(p.subjects[:3])})")
    return {"decision": "block",
            "reason": "The domain model now requires an action of a human. Before you finish, give them each "
                      "one, as numbered steps with the exact text to paste; do not do it for them:\n" + "\n".join(lines)}


def main(kind: str, stdin: str) -> str:
    data = json.loads(stdin or "{}")
    if kind == "pre":
        command = (data.get("tool_input") or {}).get("command", "")
        try:
            if not any(p.search(command) for p in quick_patterns()):
                return ""
        except Exception:
            pass  # unreadable: let the full model decide (and refuse if it is broken)
    try:
        model = Model()
    except SchemaError as e:  # the ontology itself is broken: nothing can be checked
        answer = {"pre": {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": f"The ontology is broken, nothing can be checked: {e}"}},
                  "post": {"decision": "block", "reason": f"The ontology is broken: {e}"},
                  "stop": None}[kind]
    else:
        answer = {"pre": pre, "post": post, "stop": stop}[kind](model, data)
    return json.dumps(answer, ensure_ascii=False) if answer else ""
