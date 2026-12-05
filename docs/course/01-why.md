# 1. Why: the trouble with instructions in prose

An agent working on real systems needs to know facts ("the notes app listens on port 8101"),
rules ("an app never listens on a public address") and procedures ("deploy with this command").
The usual home for all three is a Markdown file the agent reads at the start of each session:
`CLAUDE.md`, `AGENTS.md`, a skill, a wiki page.

That works well at first. Then it decays, in four ways.

## 1. Copies drift

A rule that matters is written where the agent will need it: in the global guide, in the
workspace guide, in each app's guide, in the template new apps are copied from. The audit of this
setup found the same rule written **five times**, the table of apps **three times**, and the list
of allowed icons **three times** (twice in code). One copy had already drifted.

![One rule copied into five files, against one rule cited by five files](figures/problem.svg)

## 2. Nothing checks

A sentence in a guide is a wish. If the agent misreads it, skips it after a long session, or the
human forgets it, nothing notices. At the audit, **31 of 50 rules** were only written down: no
code, no lock, no test would catch a slip.

## 3. Facts and rules are mixed

"Notes runs on 8101" (a fact that changes) sits next to "ports are in 8100–8199" (a rule that
lasts) and next to "run `systemctl --user restart notes`" (a procedure). When a fact changes, you
have to find every sentence that mentions it. When you want to check a rule, you can't, because
the facts it applies to are prose too.

## 4. The agent can't ask a precise question

"Which rules apply to this app?" "Can I deploy now?" "Is there anything the human has to do?"
With prose, the agent answers by reading and guessing. Each answer costs context, and none can be
relied on.

## The idea

Move the facts, rules and actions into a **model**: structured data with a schema, kept in git and
checked by code. Then everything else derives from it:

- the guides **cite** the rules by code (R12) instead of copying them;
- the parts of the guides that list facts (the apps table, the rule index) are **generated**;
- code **checks** the rules against the model, and against the live system;
- the dangerous actions **ask the model** before running;
- the model knows when a **human** has to act, and makes the agent say so.

That model is called an *ontology* plus a *catalog*. Chapter 2 explains the words.

---

Next: [2. The concepts](02-concepts.md)
