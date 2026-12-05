# 2. The concepts: ontology, catalog, rules, actions

Four words carry the whole pattern. They come from knowledge representation (the field behind the
Semantic Web) and from access control. You only need their plain meaning.

## Ontology: the kinds of things

An **ontology** says what kinds of things exist in a domain, what they have, and how they relate.
It doesn't list the things themselves.

- **Classes**: `App`, `Account`, `Secret`, `DataStore`, `Rule`, `Action`…
- **Attributes**: an `App` has a `slug`, an `icon`, an `endpoint` with a `port`.
- **Relations**: an app's service `runs_as` an `Account`; a `DataStore` belongs to an app.
- **Inheritance**: an `App` *is a* `Project`, so the rules about projects apply to apps too.
- **Enumerations**: closed lists of values, like `Sensitivity`: `internal`, `personal`, `private`.

![The ontology's classes, drawn from schema.yaml](figures/classes.svg)

Knowledge-representation people call this layer the **TBox** (terminology). Here it is a YAML
file per module, written in a subset of [LinkML](https://linkml.io)
(`domain/modules/<module>/schema.yaml`).

### Modules: a core and extensions

The ontology is split. A **core** module holds what any domain has: actors, accounts, hosts,
projects, resources, secrets, rules, actions, guides. An **apps** module extends it with what is
specific to web apps: endpoints, services (in this repository: the `webapps` example module). A new domain (your job, your
home) would be a new module that imports the core, without touching it.

## Catalog: the real things

The **catalog** holds the instances: *this* app, on *this* port, with *this* database, run by
*this* account. It is the **ABox** (assertions). It's plain YAML, one file per app plus one for
the infrastructure:

```yaml
App:
  - id: notes
    status: active
    icon: book
    hosting: user_service
    service: {unit: notes, scope: user, runs_as: agent}
    endpoint: {bind: 127.0.0.1, port: 8101}
    data:
      - {id: notes-db, location: notes/data/app.db, sensitivity: personal}
```

The ontology makes the catalog checkable: an unknown icon, a missing port or a typo in a relation
is an error before any rule runs.

**Secrets are references, never values.** A `Secret` entry says where the secret lives, who
created it and who can read it. A check scans the model for anything that looks like a key.

## Rules: what must hold

A **rule** is an entry too: a code to talk about it (R11), a statement, what it applies to, where
it comes from, and above all **how it holds**:

![How the rules hold, at the audit and now](figures/ladder.svg)

- **Locked**: the operating system refuses (file modes, sudoers, firewall). Strongest.
- **Checked**: a function reads the model, or the live server, and reports a breach.
- **Schema**: the shape of the data forbids it (a port outside the range can't even be written).
- **Written**: only the text. Nothing catches a slip, so every written rule is a known risk.

Most of the work is moving rules up this ladder. You also accept that some rules stay written
(say, "commit messages follow the convention"). They are then listed as known risks instead of
being forgotten.

A rule that a check enforces has a function with the same id:

```python
@check("ports-unique")
def ports_unique(ctx):
    seen = {}
    for app in ctx.all("App"):
        port = app.follow("endpoint.port")
        if port in seen:
            yield app.ref, f"port {port} already used by {seen[port]}"
        seen[port] = app.id
```

Checks come in two **levels**: `catalog` (the model alone: fast, offline, runs anywhere) and
`live` (the model against the real system, read-only: files, services, git).

**Exceptions are data too.** When a rule must not apply somewhere, an `Exemption` entry names the
rule, the subject, the reason and the date. The rule stays strong, and the exception is visible
and dated.

## Actions: who does what

An **action** is a governed verb: `deploy-user-app`, `publish-app`, `reinstall-root-tools`,
`set-app-password`. Each one has:

- an **executor**: the agent, a human or the system;
- a **privilege** (user, root) and a **channel** (the server's terminal, the phone…);
- **preconditions**: the rules that must hold before it runs;
- **triggers**: the rules whose failure makes it necessary;
- the **exact command**.

That last field matters. When only a human can do something (root, a password), the agent gives
the exact command instead of a vague "please reinstall".

## Projections: everything else is derived

A **projection** is anything produced from the model: a section of a guide, an `app.json` file,
a JSON answer for a dashboard. A projection is never edited by hand. A check compares it to what
the model would produce now, and `domain sync` rewrites it.

That's how the model becomes the **single source of truth**: other files either cite it
(R12), are generated from it, or are checked against it.

## The vocabulary, in one place

- **Ontology (TBox)**: the classes, attributes, relations and enums. `schema.yaml`.
- **Catalog (ABox)**: the real things. `catalog/*.yaml`.
- **Rule**: a constraint, with how it holds. `rules.yaml` + `checks.py`.
- **Action**: a verb, with who runs it and when. `actions.yaml`.
- **Projection**: text or data produced from the model. Guide sections, `app.json`, JSON.
- **Decision point**: the one function that answers "may I?". `domain can`.
- **Enforcement point**: a place that asks the decision point before acting. Hooks, deploy scripts, CI.

---

Previous: [1. Why](01-why.md) · Next: [3. The architecture](03-architecture.md)
