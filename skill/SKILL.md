---
name: domain
description: The domain model of this workspace, the one source of truth for its projects, services, accounts, secrets (as references), root copies, guides, rules (R01…) and actions with who runs them. Use it to answer "which port / which rule / who does X", before creating, deploying or changing a project, when a rule code is mentioned, and whenever such a fact changes.
---

# Domain

The model lives in the `agent-domain-model` repository, under `domain/`:
- the **ontology**, `modules/<module>/schema.yaml`: the kinds of things (an `App` is a `Project`…);
- the **rules and actions**, `modules/<module>/rules.yaml` and `actions.yaml`; a rule that code
  checks has a function with the same id in the module's `checks.py`;
- the **catalog**, `catalog/*.yaml`: the real things.

## Ask instead of remembering

| Question | Command |
|---|---|
| One entry, what it derives, who cites it | `domain show notes` |
| A class or an enum | `domain show App` · `domain show Sensitivity` |
| The rules for something; one rule in full | `domain rules --for notes` · `domain rules R06` |
| Who does what, with the exact command | `domain actions` · `domain actions --human` |
| May I run this action on this entry now? | `domain can deploy-app notes` (exit code 1: no, with the reasons) |
| What must a human do now? | `domain pending` |
| One value, for a script | `domain get notes endpoint.port` |
| Is it all consistent | `domain` (catalog) · `domain --live` (against the system, read-only) |
| Everything, as JSON | `domain --live --json` |

## Change a fact

1. Edit the catalog entry first, then the code.
2. `domain`; if a generated part of a guide changes, `domain sync`; then `domain --live`.
3. Commit and push the model like any repository.

A new project starts with its entry (`status: planned`): a gated command (an action's `gates`)
whose target has no entry is refused.

## Musts

- **Never a secret's value**: only where it lives (`reference`), who made it, who can read it.
- An exception is an `Exemption` with its reason and date, never a weaker rule.
- Guides cite rules by code and never restate them. The parts between `<!-- domain:… -->` markers
  are written by `domain sync`, never by hand.
- When the model names a human action, give the person its exact command; do not run it for them.
