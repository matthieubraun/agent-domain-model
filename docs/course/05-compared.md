# 5. Compared with Markdown, skills, MCP, policy engines, ontologies

A domain model doesn't replace the usual tools for steering an agent. It sits **under** them. The
question for each tool is what it does that the others don't.

![Where each way of steering an agent sits](figures/landscape.svg)

Two axes separate them:

- **Free text → typed facts**: can code read it, or only a language model?
- **Advice → enforced**: does something stop a breach, or does it depend on the agent paying
  attention?

## Instruction files: `CLAUDE.md`, `AGENTS.md`

[Memory files](https://code.claude.com/docs/en/memory) and [AGENTS.md](https://agents.md) are
read at the start of every session.

- **Good at:** how to work (tone, habits, the person's preferences), the layout of the code, the
  story behind a decision.
- **Weak at:** facts that change, rules that must hold, anything repeated across files.
- **With a model:** they stay, but shorter. They cite rules by code, and their fact tables are
  generated. Here the guides went from 1,094 lines to 680.

## Skills

A [skill](https://code.claude.com/docs/en/skills) is a folder with a `SKILL.md` whose description
is always visible and whose body is loaded when the task matches.

- **Good at:** procedures loaded on demand (how to create an app, how to use the model).
- **Weak at:** they're prose too, and copies drift. Here, a skill copied into two repositories had
  diverged before the audit.
- **With a model:** a skill is a `Guide` entry. A check compares the installed copy with its
  versioned original, and the skill teaches the agent to *ask the model* instead of
  restating it.

## MCP servers

The [Model Context Protocol](https://modelcontextprotocol.io) exposes tools and resources to an
agent through a server.

- **Good at:** typed tools, an interface several clients can share (another agent, another
  machine, a chat app).
- **Weak at:** MCP is a transport. It doesn't say what is true or what is allowed. An MCP tool
  that deploys is as unguarded as a shell command unless something checks it.
- **With a model:** a "domain" MCP server would be a thin wrapper over `domain show`, `can` and
  `pending`. Here it wasn't built: the agent already has a shell and the CLI, and an MCP server
  costs memory and context in every session. It becomes worth it when **another client** must
  read the model.

## Retrieval (RAG)

Search over documents to put relevant passages in the context.

- **Good at:** large, loosely structured knowledge.
- **Weak at:** you get passages, not answers. "Is port 8104 free?" needs a fact, not a paragraph.
- **With a model:** the questions that have exact answers go to the model. Retrieval remains for
  the rest.

## Policy engines: OPA, Cedar

[Open Policy Agent](https://www.openpolicyagent.org) (Rego) and [Cedar](https://www.cedarpolicy.com)
evaluate policies against input data at decision points.

- **Good at:** fast, auditable allow/deny decisions at scale, with a proper policy language.
- **Weak at:** they don't hold the domain's facts or explain them to an agent. You feed them data.
- **With a model:** `domain can` is a tiny policy engine in Python. In a company, the catalog
  would feed OPA, and OPA would answer at the enforcement points. The split is the same.

## Formal ontologies: OWL, RDF, SHACL

The Semantic Web stack: [RDF](https://www.w3.org/RDF/) for facts as triples,
[OWL](https://www.w3.org/OWL/) for classes and logical inference,
[SHACL](https://www.w3.org/TR/shacl/) for constraints on a graph.

- **Good at:** sharing vocabularies across organisations, rich inference, standards.
- **Weak at:** heavy tooling, a steep learning curve, and not much for agents out of the box.
- **With a model:** the same ideas, kept small. Classes and inheritance (OWL), facts (RDF),
  shapes and checks (SHACL), a few derivations (inference). LinkML was chosen because it reads
  like YAML and can **export** to OWL, SHACL and JSON Schema if needed one day.

## Service catalogs: Backstage

[Backstage's Software Catalog](https://backstage.io/docs/features/software-catalog/) describes
services, owners and APIs in YAML next to the code.

- **Good at:** a shared map of what exists and who owns it, with a web UI.
- **Weak at:** describing things, not enforcing rules or telling an agent what to do.
- **With a model:** the catalog layer is the same idea. Rules, actions and gates add enforcement.

## How they combine

- Instruction files: how to work, and pointers to the model.
- Skills: procedures that use the model.
- The model: facts, rules, actions, obligations; checked by code.
- Hooks and scripts: enforcement points that ask the model.
- MCP: an interface to the model when other clients need it.
- Policy engine: the decision point, when scale needs it.

## Prior art: what this borrows from

- **[LinkML](https://linkml.io)**: the schema language. A subset is used (classes, `is_a`,
  `range`, enums), compiled to JSON Schema by the engine itself.
- **[JSON Schema](https://json-schema.org)** with
  [python-jsonschema](https://python-jsonschema.readthedocs.io): structural validation.
- **[Palantir's Ontology](https://www.palantir.com/docs/foundry/ontology/overview/)**: objects,
  links *and actions* in one model, the operational idea of an ontology that agents act through.
- **Domain-driven design**: a [ubiquitous language](https://martinfowler.com/bliki/UbiquitousLanguage.html)
  shared by people and code.
- **XACML, OPA, Cedar**: the decision point / enforcement point split.
- **[Kubernetes admission controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)**:
  checks that run before a change is accepted, the model for the pre-command hook.
- **Infrastructure as code**: declare, then create (the `planned` status).
- **[Docs as code](https://www.writethedocs.org/guide/docs-as-code/)** and single-sourcing:
  documentation generated from the source and checked in CI.
- **[Claude Code](https://code.claude.com/docs/en/overview)**: hooks, skills, memory files, the
  places the model plugs into.

---

Previous: [4. Making rules hold](04-enforcement.md) · Next: [6. Build your own](06-build-your-own.md)
