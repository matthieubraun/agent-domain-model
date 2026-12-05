# Domain models for AI agents: a practical course

How to give a coding agent **one source of truth** about the world it works in, so that what it
reads, what it does and what it is allowed to do all come from the same place, and code checks
them.

The example throughout is a real setup: one small server, a handful of web apps, one person who
reviews and one agent (Claude Code) that builds. The ideas don't depend on it. The same pattern
works for a team's services, a company's internal tools, or any domain where an agent acts on
things that have rules.

![Architecture: ontology, rules and catalog feed one engine, which projects, enforces and shows](figures/layers.svg)

## Who it is for

- You run an agent (Claude Code, Codex, Cursor…) on real systems, with instruction files
  (`CLAUDE.md`, `AGENTS.md`), skills, maybe MCP servers.
- The instructions have grown: the same rule is written in several places, some copies are out of
  date, and nothing checks that the agent (or you) follows them.
- You don't need prior knowledge of ontologies. Python and YAML are enough.

## The chapters

1. [Why: the trouble with instructions in prose](01-why.md)
2. [The concepts: ontology, catalog, rules, actions](02-concepts.md)
3. [The architecture: files, engine, projections](03-architecture.md)
4. [Making rules hold: gates, hooks, obligations](04-enforcement.md)
5. [Compared with Markdown, skills, MCP, policy engines, ontologies](05-compared.md)
6. [Build your own, step by step](06-build-your-own.md)
7. [Benefits, limits, and when not to](07-limits.md)

Each chapter takes a few minutes to read. Chapter 6 is the one to keep open while building.

## What you end up with

- **A model in versioned YAML.** It says what kinds of things exist (the *ontology*), the real
  things (the *catalog*), the *rules*, and the *actions*, with who may run each one.
- **One command, `domain`.** It validates the model, checks it against the live system, answers
  "may I do this now?", lists what a human must do, and writes the parts of the guides that come
  from the model.
- **Guides that cite rules by code** (R12) instead of restating them, and generated sections that
  can't drift.
- **Gates.** A deploy, a service start or a repo creation passes only if the model allows it. Hooks
  apply this to the agent's commands.
- **Obligations.** When a fact requires a human action (reinstall a root copy, set a password), the
  agent is made to tell the person, once, with the exact command.
- **Views.** A dashboard page and a CI job read the same model.

## The figures

They are SVG files in `figures/`, made by `figures/make_figures.py`. Some are drawn from the model itself (the
rules by enforcement, the class tree). Run the script again when the model changes.

## The case study and this repository

The numbers and stories in the course come from the original setup (a few apps on one server).
Rule codes such as R12 or R32 are that setup's; this repository numbers its own rules (`domain
rules`). The engine, the core module and the wiring here are the same; the `webapps` module and its
catalog are an invented example to replace with your own domain. Start with
[the repository's README](../../README.md).
