#!/usr/bin/env python3
"""The domain model's command (installed as `domain`). Exit code 0 when valid, 1 on an error,
2 when the ontology itself is broken.

  domain                      validate the catalog alone (fast, offline)
  domain --live               also the catalog against the server (read-only)
  domain --live --json        the same, with what waits for the user and the rules, as JSON
  domain rules                every rule · domain rules R12: one rule · domain rules --for notes
  domain actions              who does what · domain actions --human: what only the user does
  domain show <id|Class|Enum> one entry (its data, what it derives, who cites it), a class, an enum
  domain can <action> [id]    may this action run now on this entry? exit code 1 when not
  domain pending              what the model requires of the user now, with the exact commands
  domain get <id> <path>      one value: domain get notes endpoint.port
  domain sync                 rewrite the generated parts of the guides from the catalog
  domain schema               the JSON Schema compiled from the ontology
  domain hook pre|post|stop   Claude Code's hooks (JSON on stdin, JSON answer on stdout)

Options: --quiet (problems only), --strict (warnings fail too).
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from ontology import (Model, SchemaError, describe, describe_type, module_of, rules_for,
                      sync_guides)

ICONS = {"written": "📝", "schema": "📐", "checked": "⚙️", "locked": "🔒"}
CTX: dict = {}  # --root: check or sync against another workspace (a preview, a test)
EXECUTORS = {"human": "👤", "agent": "🤖", "system": "⚙"}


def summary(model: Model) -> list[str]:
    cat, schema = model.catalog, model.schema
    counts = Counter(i.cls for i in cat.instances)
    how = Counter(i.get("enforcement") for i in cat.instances if i.cls == "Rule")
    things = " · ".join(f"{n} {c}" for c, n in sorted(counts.items(), key=lambda x: -x[1]))
    return [
        f"Ontology: {len(schema.modules)} modules ({', '.join(schema.modules)}) · "
        f"{len(schema.classes)} classes · {len(schema.enums)} enums",
        f"Catalog: {things}",
        "Rules: " + " · ".join(f"{ICONS[k]} {how[k]} {k}" for k in ("locked", "checked", "schema", "written")),
    ]


def check(model: Model, args) -> int:
    report = model.validate(live=args.live, **CTX)
    if args.json:
        print(json.dumps(as_json(model, report, args.live), ensure_ascii=False, indent=1))
        return 1 if report.errors else 0
    if not args.quiet:
        print("\n".join(summary(model)))
    codes = {r.id: r.get("code") for r in model.catalog.instances if r.cls == "Rule"}
    for f in sorted(report.findings, key=lambda f: (f.severity != "error", f.rule, f.subject)):
        mark = "❌" if f.severity == "error" else "⚠️"
        rule = f"{codes[f.rule]} {f.rule}" if codes.get(f.rule) else f.rule
        print(f"{mark} [{rule}] {f.subject} — {f.message}")
    if report.exempted and not args.quiet:
        print(f"↷ {len(report.exempted)} accepted exception(s): " + ", ".join(e.id for _, e in report.exempted))
    errors, warnings = len(report.errors), len(report.warnings)
    scope = "catalog + live" if args.live else "catalog"
    if errors:
        print(f"❌ {errors} error(s), {warnings} warning(s) ({scope})")
    elif not args.quiet or warnings:
        print(f"✅ Valid ({scope}) · {len(report.ran)} checks · {warnings} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


def pending_json(p) -> dict:
    return {"action": p.action.id, "label": p.action.get("label"), "command": p.command,
            "via": p.action.get("via"), "why": p.why, "subjects": p.subjects}


def as_json(model: Model, report, live: bool) -> dict:
    """The whole state in one read (for a dashboard): the findings, what waits for the user, the rules."""
    rules = {r.id: r for r in model.catalog.instances if r.cls == "Rule"}
    findings = sorted(report.findings, key=lambda f: (f.severity != "error", rules[f.rule].get("code", "") if f.rule in rules else f.rule, f.subject))
    return {
        "live": live,
        "ran": len(report.ran),
        "errors": len(report.errors),
        "warnings": len(report.warnings),
        "findings": [{"rule": f.rule, "code": rules[f.rule].get("code") if f.rule in rules else None,
                      "label": rules[f.rule].get("label") if f.rule in rules else None,
                      "severity": f.severity, "subject": f.subject, "message": f.message} for f in findings],
        "exempted": [{"id": e.id, "rule": f.rule, "subject": f.subject, "reason": e.get("reason")} for f, e in report.exempted],
        "pending": [pending_json(p) for p in model.pending(**CTX)] if live else [],
        "rules": [{"code": r.get("code"), "id": r.id, "label": r.get("label"), "statement": r.get("statement"),
                   "enforcement": r.get("enforcement"), "severity": r.get("severity") or "error",
                   "applies_to": r.get("applies_to")}
                  for r in sorted(rules.values(), key=lambda r: r.get("code", ""))],
    }


def rule_line(rule) -> str:
    return f"{rule.get('code')} {ICONS[rule.get('enforcement')]} {rule.get('label')}   ({rule.id})"


def rules(model: Model, args) -> int:
    ctx = model.context(**CTX)
    all_rules = sorted(ctx.all("Rule"), key=lambda r: r.get("code", ""))
    if args.for_:
        hits = model.catalog.find(args.for_)
        if not hits:
            print(f"Nothing is called '{args.for_}'.")
            return 1
        for rule in rules_for(ctx, hits[0]):
            print(rule_line(rule))
        return 0
    if not args.target:
        for rule in all_rules:
            print(f"[{module_of(rule)}] " + rule_line(rule))
        return 0
    rule = next((r for r in all_rules if args.target in (r.id, r.get("code"))), None)
    if rule is None:
        print(f"No rule '{args.target}'.")
        return 1
    print(rule_line(rule))
    print(f"  {rule.get('statement')}")
    how = rule.get("enforcement")
    print(f"  {ICONS[how]} {how}" + (f", {rule.get('level')}" if rule.get("level") else "")
          + (f", {rule.get('severity')}" if rule.get("severity") else "")
          + (f" · by {rule.get('checked_by')}" if rule.get("checked_by") else "")
          + (f" · schema {rule.get('constrains')}" if rule.get("constrains") else ""))
    if rule.get("description"):
        print(f"  {rule.get('description')}")
    if rule.get("applies_to"):
        print(f"  applies to: {rule.get('applies_to')}")
    for source in rule.get("sources", []):
        print(f"  source: {source}")
    for inst, slot in model.catalog.incoming.get(rule, []):
        what = {"preconditions": "precondition of", "triggered_by": "calls for", "rule": "exception:"}.get(slot, slot)
        print(f"  ← {what} {inst.ref}")
    return 0


def actions(model: Model, args) -> int:
    ctx = model.context(**CTX)
    for a in sorted(ctx.all("Action"), key=lambda a: (a.get("executor"), a.id)):
        if args.human and a.get("executor") != "human":
            continue
        where = f" · {a.get('via')}" if a.get("via") else ""
        print(f"{EXECUTORS[a.get('executor')]} {a.id:<26} {a.get('label')}  [{a.get('privilege')}{where}]")
        if a.get("command"):
            print(f"   {a.get('command')}")
        if a.many("then_requires"):
            print(f"   puis : {', '.join(x.id for x in a.many('then_requires'))}")
    return 0


def show(model: Model, args) -> int:
    name = args.target or ""
    if name in model.schema.classes or name in model.schema.enums:
        print("\n".join(describe_type(model.schema, name)))
        members = [i for i in model.catalog.instances if model.schema.is_subclass(i.cls, name)]
        if members:
            print(f"\n{len(members)} entr(y/ies):")
            print("\n".join(f"  {i.id:<26} {i.get('label') or i.get('display_name') or ''}" for i in members))
        return 0
    model.context(**CTX)  # the derived facts
    hits = model.catalog.find(name)
    for inst in hits:
        print("\n".join(describe(inst, model.catalog)))
    if not hits:
        print(f"Nothing is called '{name}'.")
    return 0 if hits else 1


def sync(model: Model, args) -> int:
    if model.broken:
        print("❌ The catalog is invalid: fix it first (domain).")
        return 1
    try:
        changed = sync_guides(model.context(**CTX))
    except ValueError as e:
        print(f"❌ {e}")
        return 1
    print("\n".join(f"✏️ {c}" for c in changed) or "✅ The guides are up to date.")
    return 0


def can(model: Model, args) -> int:
    if not args.target:
        print("usage: domain can <action> [id]")
        return 2
    try:
        v = model.can(args.target, args.extra, **CTX)
    except ValueError as e:
        print(f"❌ {e}")
        return 1
    what = f"{v.action.id} {v.target.id if v.target else ''}".strip()
    for f in v.blocking:
        print(f"❌ [{f.rule}] {f.subject} — {f.message}")
    for r in v.reminders:
        print(f"📝 {r.get('code')} {r.get('label')}: nothing checks it, make sure yourself")
    print(f"✅ Allowed: {what}" if v.ok else f"⛔ Refused: {what} ({len(v.blocking)} reason(s))")
    return 0 if v.ok else 1


def pending(model: Model, args) -> int:
    items = model.pending(**CTX)
    if args.json:
        print(json.dumps([pending_json(p) for p in items], ensure_ascii=False, indent=1))
        return 0
    if not items:
        print("✅ Nothing waits for a human.")
    for n, p in enumerate(items, 1):
        print(f"{n}. 👤 {p.action.get('label')} [{p.action.get('via') or '?'}]")
        print(f"   {p.command or '(no command: domain show ' + p.action.id + ')'}")
        print(f"   why: {p.why} — {', '.join(p.subjects[:4])}")
    return 0


def get(model: Model, args) -> int:
    hits = model.catalog.find(args.target or "")
    value = hits[0].follow(args.extra) if hits and args.extra else None
    if value is None or hasattr(value, "ref"):
        return 1
    print(value)
    return 0


def hook(model_unused, args) -> int:
    from agent_hooks import main as run
    out = run(args.target or "", sys.stdin.read())
    if out:
        print(out)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="domain", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", default="check",
                        choices=["check", "show", "rules", "actions", "sync", "schema",
                                 "can", "pending", "get", "hook"])
    parser.add_argument("target", nargs="?")
    parser.add_argument("extra", nargs="?")
    parser.add_argument("--json", action="store_true", help="check, pending: as JSON")
    parser.add_argument("--live", action="store_true", help="also check against the server (read-only)")
    parser.add_argument("--for", dest="for_", metavar="ID", help="rules: those that apply to this entry")
    parser.add_argument("--human", action="store_true", help="actions: only what the user does")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--strict", action="store_true", help="warnings fail too")
    parser.add_argument("--root", help="another workspace (to preview a branch without touching the live files)")
    args = parser.parse_args()
    if args.root:
        CTX["apps_root"] = Path(args.root)
    if args.command == "hook":  # loads the model itself, and answers even when it is broken
        return hook(None, args)
    try:
        model = Model()
    except SchemaError as e:
        print(f"❌ The ontology is broken: {e}")
        return 2
    if args.command == "schema":
        print(json.dumps(model.schema.json_schema(), ensure_ascii=False, indent=1))
        return 0
    return {"check": check, "show": show, "rules": rules, "actions": actions,
            "sync": sync, "can": can, "pending": pending, "get": get}[args.command](model, args)


if __name__ == "__main__":
    sys.exit(main())
