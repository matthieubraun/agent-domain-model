# 6. Build your own, step by step

The order matters more than the code: **audit, then model, then derive, then enforce**. Each phase
is useful on its own, so you can stop after any of them. Here, each phase was prepared on a branch
and applied only after review.

## Phase 0: audit what you already have

Before writing any schema, read every instruction file, script and config the agent touches, and
list:

1. **The things**: apps, services, ports, accounts, secrets (where they live, never their value),
   data and how sensitive it is, scripts installed as root.
2. **The rules**, each with where it's written and how it holds today (locked, checked, written).
3. **The actions**, each with who runs it (agent, human, system) and with what privilege.
4. **The duplicates and contradictions.** These are your first wins.
5. **The open decisions** for the person who owns the system. Ask them, don't guess.

Write it down (here: `AUDIT.md`). It becomes the `sources` of the rules later.

## Phase 1: the schema, the catalog, the validator

**1. Write the core ontology.** Start with a handful of classes. In a LinkML subset, a class is:

```yaml
classes:
  App:
    is_a: Project
    attributes:
      slug: {required: true, pattern: "^[a-z0-9-]+$"}
      icon: {range: AppIcon, required: true}
      endpoint: {range: Endpoint, inlined: true}
enums:
  AppIcon:
    permissible_values: {wallet: {}, home: {}, book: {}}
```

**2. Fill the catalog** with the real things, one file per project. Run the validator after each
file: a schema that accepts your real data on the first try is probably too loose.

**3. Write the validator.** Its core fits in a page:

```python
import yaml, jsonschema
from pathlib import Path

CHECKS = {}
def check(rule_id, level="catalog"):
    def register(fn):
        CHECKS[rule_id] = (level, fn)
        return fn
    return register

def json_schema(classes, enums):
    """LinkML-ish classes -> one JSON Schema per class (attributes, required, enums, patterns)."""
    ...  # map range -> type / enum / $ref, required, pattern, minimum_value, multivalued -> array

def validate(catalog, rules, live=False):
    findings = []
    for cls, entries in catalog.items():           # 1. structure
        for e in entries:
            for err in jsonschema.Draft202012Validator(SCHEMAS[cls]).iter_errors(e):
                findings.append(("schema", f"{cls}:{e.get('id')}", err.message))
    for rule in rules:                             # 2. rules
        level, fn = CHECKS.get(rule["id"], (None, None))
        if fn and (level == "catalog" or live):
            findings += [(rule["id"], s, m) for s, m in fn(catalog)]
    return findings
```

**4. Make every rule an entry**, with its `code`, `statement`, `enforcement`, `applies_to` and
`sources`. A rule marked `checked` without a registered function is itself an error (a meta-rule),
so the model can't claim more than the code does.

**5. Test by breaking things.** For each checked rule, one test copies the real catalog, breaks
one fact and expects that rule to fire. This proves the check works, and that the real catalog is
valid today.

**6. Add the live level.** Checks that read the system (is the service running? is the installed
copy identical to its source? does `sudo -l` list exactly the allowed commands?). Read-only, and
**never** reading private data: if a check would need private data to run, it can't exist.

## Phase 2: the guides point to the model

**7. Move the agent's instruction files into the repository** and leave links at their usual
places, so they get versioned and reviewed like code.

**8. Replace restated rules with citations** ("handle per app (R12)"). Keep in the guides only what
is theirs: how to work with the person, the code layout, the history.

**9. Generate the fact sections.** A view is a function from the model to text. `sync` writes it
between markers, and a live check fails when the text differs:

```python
@view("rule-list")
def rule_list(ctx):
    return "\n".join(f"- {r.code} {ICON[r.enforcement]} {r.label}" for r in sorted(ctx.all("Rule")))
```

**10. Give the agent a skill** that says which command answers which question. That's how the
agent learns to *ask* instead of *remember*.

## Phase 3: the rules hold

**11. The decision point.** `can(action, target)`: run the checks, keep the findings that concern
the target, block on errors and on any finding of a precondition, and return the reasons and the
reminders.

**12. The enforcement points.** Wrap the risky commands (`deploy-app`) and make the root scripts
call the gate as an unprivileged user. Then add the agent's hooks, in the project's
`.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
      "command": "/path/to/agent-domain-model/hooks/pre-bash", "timeout": 60}]}],
    "PostToolUse": [{"matcher": "Edit|Write", "hooks": [{"type": "command",
      "command": "/path/to/agent-domain-model/hooks/post-edit"}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "/path/to/agent-domain-model/hooks/stop"}]}]
  }
}
```

The pre-command hook reads the tool call as JSON on stdin and answers with a JSON decision.
Declare the gates in the actions (`gates: [{pattern, target_by}]`), and read only those patterns
before loading the model, so ordinary commands pass fast.

**13. Obligations.** `pending()`: for each failing trigger rule, the human action that resolves
it, with its command. The end-of-turn hook announces new ones once and remembers what it said.

**14. CI.** Run the catalog level and the tests on every push:

```yaml
on: {push: {branches: [main]}, pull_request: {}}
jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with: {python-version: "3.12", cache: pip}
      - run: pip install -r requirements.txt
      - run: python domain/validate.py
      - run: python -m unittest discover -s domain/tests
```

On a private repository this uses about one minute of the free monthly allowance per push, and it
never delays anything on the server.

## Habits that keep it alive

- **A fact changes → change its entry first**, then the code, then `sync`, then the live check.
- **A new rule → its code, its enforcement, its test.** If it can only be written, say so: 📝 is
  an honest label.
- **An exception → an `Exemption`** with its reason and date, never a weaker rule.
- **A journal per phase**: the concepts met, the choices made and why. That's how this course was
  written.
- **Stop after each phase** and have a person review the diff before it goes live.

## Sizes, for reference

- The engine: about 2,000 lines of Python, 6 dependencies (PyYAML, jsonschema and its own).
- The model: 2 modules, 23 classes, 25 enums, 65 rules, 17 actions.
- The tests: 73, about 20 seconds.
- A full live check: about 2 seconds.

---

Previous: [5. Compared](05-compared.md) · Next: [7. Benefits and limits](07-limits.md)
