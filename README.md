# agent-domain-model

**One source of truth for an AI coding agent: the facts, rules and actions of the systems it works
on, in versioned YAML, checked by code, and enforced before the agent acts.**

## The problem

An agent that works on real systems (servers, apps, data) gets its knowledge from instruction
files: `CLAUDE.md`, `AGENTS.md`, skills. That works at first, then it decays:

- **Copies drift.** A rule that matters gets written in every file where it might be needed. In the
  setup this comes from, one rule existed in five places, the list of apps in three, and one copy
  was already wrong.
- **Nothing checks.** A sentence is a wish. At the first audit, 31 of 50 rules were only written
  down: nothing would catch a slip, by the agent or by the person.
- **Facts, rules and procedures are mixed.** "Notes runs on 8101", "ports are in 8100–8199" and
  "restart it with this command" sit side by side in prose. When a fact changes, every sentence
  that mentions it must be found by hand.
- **The agent can't ask a precise question.** "Which rules apply here?", "May I deploy now?", "Is
  anything waiting for the human?" are answered by reading and guessing.

## What exists, and where it stops

![Where each way of steering an agent sits](docs/course/figures/landscape.svg)

- **Instruction files** ([AGENTS.md](https://agents.md), `CLAUDE.md`): great for how to work.
  Weak for facts that change and rules that must hold: it's all prose, and nothing enforces it.
- **Skills**: procedures loaded on demand. Still prose, and their copies drift too.
- **MCP servers** ([Model Context Protocol](https://modelcontextprotocol.io)): typed tools shared
  by several clients. A transport, though: it doesn't say what is true or allowed.
- **Retrieval (RAG)**: finds passages, not answers. "Is port 8104 free?" needs a fact.
- **Hooks alone**: they can block a command, but each one hard-codes its own rules.
- **Policy engines** ([OPA](https://www.openpolicyagent.org), [Cedar](https://www.cedarpolicy.com)):
  sound allow/deny decisions, but they don't hold the domain's facts or explain them to an agent.
- **Formal ontologies** ([OWL](https://www.w3.org/OWL/), [RDF](https://www.w3.org/RDF/),
  [SHACL](https://www.w3.org/TR/shacl/)): rich and standard, but heavy, and not built for agents.
- **Service catalogs** ([Backstage](https://backstage.io/docs/features/software-catalog/)):
  describe what exists, but enforce nothing.

## The approach

A small **domain model** sits under all of these:

![Architecture](docs/course/figures/layers.svg)

1. **An ontology** says what kinds of things exist (apps, accounts, data, secrets, rules,
   actions), in a subset of [LinkML](https://linkml.io).
2. **A catalog** lists the real things, validated against it. Secrets appear only as references.
3. **Rules** say how they hold: 🔒 locked by the system, ⚙️ checked by code, 📐 by the schema, or
   📝 only written (a known risk, listed as such).
4. **Actions** say who runs them (agent, human, system) and their preconditions. Their **gates**
   are the shell commands that perform them. The agent's hook asks the model before running one,
   and nothing gets created before its entry exists.
5. **Obligations.** When a human must act (reinstall a root copy, choose a password), the agent is
   made to tell them, once, with the exact command.
6. **Projections.** The parts of the guides that list facts are generated and checked, so they
   can't drift. Guides cite rules by code (R12) instead of restating them.

Everything goes through one command, `domain`, used by the agent, the hooks, CI and any dashboard.
It's about 2,000 lines of Python with two dependencies (PyYAML and jsonschema), and nothing runs
in the background.

**New to the idea? [The course](docs/course/README.md)** explains it in seven short chapters, with
the case study it comes from.

## Built on, and inspired by

- **[LinkML](https://linkml.io)**: the schema language (a subset), and
  **[JSON Schema](https://json-schema.org)** with
  [python-jsonschema](https://python-jsonschema.readthedocs.io) to validate the catalog.
- **[Palantir's Ontology](https://www.palantir.com/docs/foundry/ontology/overview/)**: objects,
  links *and actions* in one model that people and programs act through.
- **XACML, OPA, Cedar**: one decision point (`domain can`), several enforcement points (hooks,
  scripts, CI).
- **[Kubernetes admission controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)**
  and **infrastructure as code**: check before a change, declare before creating.
- **Domain-driven design**: a [ubiquitous language](https://martinfowler.com/bliki/UbiquitousLanguage.html)
  shared by people and code.
- **[Docs as code](https://www.writethedocs.org/guide/docs-as-code/)**: documentation generated
  from the source and checked in CI.
- **[Claude Code](https://code.claude.com/docs/en/overview)**: [hooks](https://code.claude.com/docs/en/hooks),
  [skills](https://code.claude.com/docs/en/skills) and memory files, where the model plugs in.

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

MIT © Matthieu Braun, see [LICENSE](LICENSE).
