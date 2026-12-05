# agent-domain-model

A small, working **domain model for AI coding agents**: one versioned source of truth for the
facts, rules and actions of the systems an agent works on, checked by code and wired into the
agent's hooks.

- **An ontology** (a subset of [LinkML](https://linkml.io) in YAML): the kinds of things.
- **A catalog**: the real things, validated against the ontology.
- **Rules** with how each one holds (🔒 locked, ⚙️ checked, 📐 schema, 📝 written) and checks in Python.
- **Actions** with who runs them (agent, human, system), their preconditions and their **gates**:
  the shell commands that perform them, which the agent's hook stops when the model says no.
- **Obligations**: when a human must act (reinstall a root copy, choose a password), the agent is
  made to tell them, once, with the exact command.
- **Generated guides**: the parts of `AGENTS.md` / `CLAUDE.md` that list facts are written by the
  model and checked, so they can't drift.

![Architecture](docs/course/figures/layers.svg)

**New to the idea? Read [the course](docs/course/README.md) first** (seven short chapters: why, the
concepts, the architecture, enforcement, comparison with Markdown / skills / MCP / OPA / OWL, a
recipe, the limits).

## Try it

Python 3.11 or later.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
bin/domain                       # validate the example catalog
bin/domain rules --for notes     # the rules that apply to an app
bin/domain can deploy-app notes  # may the agent deploy it now?
bin/domain --live                # against the workspace (read-only)
bin/domain pending               # what a human must do now
bin/domain sync                  # rewrite the generated parts of example/workspace/AGENTS.md
.venv/bin/python -m unittest discover -s domain/tests
```

The example is **invented**: a server with two apps, `notes` (personal data, run by the agent's
account) and `budget` (private data, its own account), and a third one only planned, `recipes`.
`--live` is deliberately not all green: the root copy of Budget's deploy script is missing and
the services don't exist on your machine, so you see what findings and pending actions look like.

## Make it yours

1. **Point it at your workspace**: `domain.yaml` says where the folder the catalog describes is
   (`workspace: ..` for the folder that holds this repository; `DOMAIN_WORKSPACE` overrides it).
2. **Keep `domain/modules/core`**, replace `domain/modules/webapps` with a module for your own
   domain (same five files: `schema.yaml`, `rules.yaml`, `actions.yaml`, `checks.py`, `views.py`),
   and `domain/catalog/` with your own entries. Run `bin/domain` after each file.
3. **Write the tests as you go**: break one fact, expect one rule (`domain/tests/test_catalog.py`).
4. **Wire the agent** (Claude Code here; the idea carries over to other agents with hooks):
   - link the command: `ln -s "$PWD/bin/domain" ~/.local/bin/domain`;
   - copy `claude/settings.json` to your workspace's `.claude/settings.json` and replace
     `/path/to/agent-domain-model` with this repository's path;
   - install the skill: `mkdir -p ~/.claude/skills/domain && cp skill/SKILL.md ~/.claude/skills/domain/`;
   - put the generated markers in your `AGENTS.md` / `CLAUDE.md` (see `example/workspace/AGENTS.md`)
     and declare it as a `Guide` in the catalog, then `bin/domain sync`.
5. **CI**: `.github/workflows/validate.yml` runs the catalog level and the tests on every push.

## Layout

```text
domain/ontology.py        the engine: loads the modules, compiles the schema, runs the checks
domain/validate.py        the `domain` command
domain/agent_hooks.py     the agent's hooks (pre-command gate, post-edit validation, end-of-turn)
domain/quick_gate.py      the hook's fast path (reads only the gates' patterns)
domain/modules/core/      the core: actors, accounts, projects, data, secrets, actions, rules, guides
domain/modules/webapps/   an example domain module
domain/catalog/           the example catalog (invented)
domain/tests/             each rule broken on purpose; the gates and the hooks
example/workspace/        the folder the example catalog describes
docs/course/              the course and its figures
```

Dependencies: PyYAML and jsonschema. No server, no database: the model is files, the engine runs
on demand.

## Limits, in one paragraph

Hooks catch mistakes, not a hostile agent (it can edit them): real guarantees stay with the
operating system, and the model says which rules are locked and which are only checked. The model
only knows what is declared, costs upkeep, and its always-loaded rule index costs context. See
[chapter 7](docs/course/07-limits.md).

## License

MIT, see [LICENSE](LICENSE).
