# 3. The architecture: files, engine, projections

![Architecture: ontology, rules and catalog feed one engine, which projects, enforces and shows](figures/layers.svg)

## The repository

One git repository holds the model, the engine and the wiring (this one, laid out the same way):

```text
agent-domain-model/
├── domain/
│   ├── modules/
│   │   ├── core/          schema.yaml · rules.yaml · actions.yaml · checks.py · views.py
│   │   └── webapps/       the same five files, for an example domain
│   ├── catalog/           one YAML per app, infra.yaml
│   ├── ontology.py        loads the modules, compiles the schema, runs the checks
│   ├── validate.py        the `domain` command
│   ├── agent_hooks.py     the agent's hooks (chapter 4)
│   └── tests/             each rule broken on purpose, and the gates
├── example/workspace/     the folder the example catalog describes (AGENTS.md, two apps)
├── hooks/                 tiny shell scripts the agent's settings call
├── claude/settings.json   the hooks' configuration
├── skill/SKILL.md         teaches the agent to ask the model
├── bin/domain             the command
├── domain.yaml            where the workspace is
└── .github/workflows/     validation on every push
```

The engine is about 2,000 lines of Python. Its dependencies are PyYAML and `jsonschema`, nothing
else.

## Loading: from YAML to a checked graph

1. **Read the modules.** Each `schema.yaml` declares classes and enums in a LinkML subset
   (`is_a`, `range`, `required`, `multivalued`, `pattern`, `minimum_value`…). Imports resolve
   (`apps` imports `core`).
2. **Compile to JSON Schema.** The engine translates the ontology into a JSON Schema and validates
   every catalog entry against it. Unknown fields, wrong types and enum values outside the list
   fail here. This is the 📐 *schema* level.
3. **Link the instances.** A string in a field whose range is a class (`runs_as: claude`) becomes a
   reference to that entry. A dangling reference is an error.
4. **Derive facts.** Small inference functions add what the catalog implies without saying it.
   Example: *the account that runs a service can read that app's data*. Rules then see both the
   written and the derived facts.
5. **Run the checks.** Every `@check` function yields `(subject, message)` pairs. A finding has
   the rule's severity (error or warning). Exemptions filter it. The result is a report.

## The command

Everything goes through one command-line tool, `domain`. People use it, agents use it, and so do
scripts, hooks, the dashboard and CI:

```bash
domain                        # validate the catalog (offline, fast)
domain --live                 # also against the server (read-only)
domain --live --json          # the same, plus pending actions and rules, as JSON
domain show notes             # one entry, what it derives, who cites it
domain rules --for notes      # the rules that apply, following is_a and parts
domain can deploy-app notes   # the decision: yes or no, with reasons
domain pending                # what a human must do now, with exact commands
domain sync                   # rewrite the generated parts of the guides
```

A CLI is the simplest interface that every consumer understands: an agent runs it with its shell
tool, a shell script reads its exit code, a web app parses its JSON.

## Guides are entities too

For an ontology *applied to agents*, the instruction files belong to the domain. Each one has a
`Guide` entry: where the agent reads it, where its versioned original lives, and **when it is
loaded**:

- `always`: in every session (the global and workspace guides, the memory index). Every line
  costs context in every session.
- `on_demand`: when the agent decides to read it (an app's guide).
- `on_trigger`: when its description matches the task (a skill).

![What single-sourcing changed in the guides](figures/context.svg)

The loading mode makes the **context budget** visible. It's why the always-loaded guide contains a
one-line *index* of the rules (code, enforcement, label), while the full statement comes from
`domain rules R12` on demand.

### Generated sections

A guide marks the parts the model writes:

```markdown
## Rules
<!-- domain:rule-list -->
- R01 ⚙️ No private data in an app run by the agent
- R02 ⚙️ Private data ⇒ a system service under its own account
…
<!-- /domain:rule-list -->
```

`domain sync` rewrites everything between the markers. A live check (R17 here) fails when a marked part
differs from what the model would write, so a hand edit is caught.

### Installed copies

Agents read guides from fixed places (`~/.claude/CLAUDE.md`, `~/.claude/skills/x/SKILL.md`). The
original lives in the repository. The entry knows both, and a check (R19 here) reports a copy that
differs from its original. In the audit, a stale copy of a skill was exactly this kind of
forgotten difference.

## Code that repeats the model

Some lists must exist in code: the UI can only draw the icons it imports. Those copies can't be
removed, so they are **declared** (an `EnumCopy` entry: which enum, which file, which variable)
and a live check compares them (R20 here). That's the same idea as the generated guide sections, this
time for code.

## Views: who reads the model

- **The agent**: through the `domain` skill and the guides.
- **The person**: through a dashboard page that runs `domain --live --json` every 10 minutes and
  shows the pending actions (with a copy button for the command), the findings and the rules. A
  pending action also becomes an alert on the dashboard's home page.
- **CI**: GitHub Actions runs the catalog validation and the tests on every push. It can't see the
  server, so it runs the `catalog` level only (chapter 4).

---

Previous: [2. The concepts](02-concepts.md) · Next: [4. Making rules hold](04-enforcement.md)
