# 7. Benefits, limits, and when not to

## What it brings

- **One place for each fact.** A port, a login, a rule lives once. The rest cites it, is generated
  from it, or is checked against it.
- **Questions with exact answers.** "Which rules apply here?", "May I deploy?", "What must the
  human do?" cost the agent one command, not a page of reading.
- **Rules you can count.** Each rule says how it holds. The written-only ones are a visible list of
  risks, not a surprise.
- **Mistakes caught before they land.** The gates and hooks refuse a deploy of uncommitted work, a
  service with no catalog entry, or a release while a root copy is stale.
- **The human asked at the right moment**, with the exact command, once.
- **Instructions that shrink.** The always-loaded guide holds an index; details load on demand.
- **It transfers.** The vocabulary (catalog, policy, PDP/PEP, obligations, drift detection) is the
  one used by platform, security and compliance teams.

## Its limits

- **It doesn't make the agent obey.** Hooks catch mistakes, not malice: the agent can edit them.
  Real guarantees still come from the operating system (permissions, root-owned copies, sudoers).
  The model's job is to *say* which rules are locked and which are only checked.
- **It only knows what is declared.** Something that isn't in the catalog isn't checked. A new app
  must start with its entry, and that's why the entry-first rule is itself gated.
- **It costs upkeep.** Every new fact needs an entry, every rule a check and a test. Small setups
  pay this back through fewer drifts. A setup that changes once a year may not.
- **It costs context.** The rule index is loaded in every session: the always-loaded guide grew
  from 5.2 to 8.3 KB while the total shrank.
- **Live checks need access.** Some can only run on the server, and some must never run (anything
  that would read private data). CI sees the catalog level only.
- **Pattern matching on commands is shallow.** The pre-command hook recognises the commands it
  knows. A deploy done another way (a script with a new name, a remote machine) isn't gated.
  Here, deploys from the person's PC don't go through it, and that's written down as an accepted
  exception.
- **It's not a full ontology.** No OWL reasoning, no shared vocabularies, no SPARQL. If you need
  those, LinkML can export to them, but that's a different project.

## When not to do it

- One project, one person, rules that fit on a screen: a good `AGENTS.md` is enough.
- Nothing the agent does can break anything important: enforcement adds friction for no gain.
- Nobody will keep the catalog up to date: a stale model is worse than none, because it is
  trusted.

## When it pays off

- Several projects share rules, and instruction files are starting to repeat each other.
- The agent performs actions with consequences (deploys, root, data, money).
- Some steps need a human, and they get forgotten.
- You want to know, with a number, how many of your rules really hold.

## Where to go next

- **Feed a real policy engine** (OPA, Cedar) from the catalog, once decisions need to scale.
- **Expose the model over MCP** when a second client (another agent, a chat app, a teammate's
  machine) needs it.
- **Add a module** for another domain (work, home) on the same core.
- **Export to OWL or SHACL** with LinkML's tools, to meet a formal ontology halfway.

---

Previous: [6. Build your own](06-build-your-own.md) · Back to [the contents](README.md)
