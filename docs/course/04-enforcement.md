# 4. Making rules hold: gates, hooks, obligations

A model that only reports is a better linter. The third step is to make the important actions
**ask the model first**, and to make the model say when a human must act.

## One decision point, several enforcement points

Access control has a classic split ([XACML](https://en.wikipedia.org/wiki/XACML) named it, and
[OPA](https://www.openpolicyagent.org) and [Cedar](https://www.cedarpolicy.com) use it today):

- a **policy decision point** (PDP) answers "may this happen?";
- **policy enforcement points** (PEPs) sit where things happen and ask it.

![One decision point, several enforcement points](figures/gate.svg)

Here the decision point is `domain can <action> <entry>`. An action is allowed when:

1. no **error** concerns the entry (its catalog data, its parts, its live state);
2. every **precondition** of the action holds, *even if it's only a warning*. For example, "the
   repository is committed and pushed" is a warning while you work but blocks a deploy;
3. the preconditions that nothing checks (📝) come back as **reminders**, never as a silent pass.

Four enforcement points call it:

- **`deploy-app <slug>`**, the normal way to deploy an app: the gate, the tests, the build, the
  restart, then a health check.
- **The frozen root deploy script.** It is root-owned and the agent can't edit it. It runs the gate
  *as the unprivileged user*, never as root, and refuses when the model can't be found.
- **The agent's hook** (below), on every shell command that deploys, starts a service, publishes
  an address or creates a repository.
- **CI**, on every push, for the part that can be checked away from the server.

Change a rule, and all four follow at once. That's the point of having a single decision point.

## Hooks: the agent's enforcement point

Claude Code runs [hooks](https://code.claude.com/docs/en/hooks): commands configured in a
`settings.json` that fire on events. Three are used:

- **Before a shell command** (`PreToolUse`, matcher `Bash`): if the command performs a gated
  action, ask `domain can`. On "no", the hook blocks the command and the agent sees the reasons.
  Which commands are gated is data: each action lists its `gates`, a regular expression with an
  optional `target` group matched against an attribute of the entries:

  ```yaml
  - id: deploy-app
    gates:
      - {pattern: "\\bdeploy-app\\s+(?P<target>[\\w-]+)", target_by: slug}
  ```
- **After an edit** (`PostToolUse`, `Edit|Write`): if the file is part of the model, validate it
  and show the errors straight away.
- **At the end of a turn** (`Stop`): if the model requires something of the human that they
  haven't been told yet, block the end of the turn with instructions to tell them (next section).

Two design details make hooks bearable:

- **Sort before loading the model.** Every shell command goes through the pre-command hook, so
  the ordinary ones must pass fast: the hook first reads only the gates' patterns, and loads the
  model only when a command really performs a gated action.
- **Decide how to fail.** If the check itself breaks, the pre-deploy hook **refuses**: if it can't
  verify, it doesn't deploy (*fail-closed*). The end-of-turn hook never blocks twice in a row, so a
  bug can't trap the session in a loop (*fail-open*).

A hook guards against **mistakes, not against a hostile agent**: the agent can edit the hook's
files. The hard locks stay with the operating system (sudoers, file modes, root-owned copies). The
model knows the difference: those rules are 🔒 *locked*, the hook-enforced ones ⚙️ *checked*.

## Lifecycle: declare, then create

![An app's life: declared, then created, then retired](figures/lifecycle.svg)

An app has a status: `planned` (the entry exists, nothing else), `active`, `retired`. The entry
comes **first**: without it, the hook refuses `gh repo create`, `systemctl --user enable --now`
and `publish-app`. This is the principle of infrastructure as code
([Terraform](https://developer.hashicorp.com/terraform), Kubernetes): declare the desired state,
then make reality match it, never the other way round.

## Obligations: when it is the human's turn

Some actions only a human can run: root commands, choosing a password, enrolling a fingerprint.
The model knows *when* one becomes necessary:

- an **installed copy differs from its source** → the action that installs it (its `installed_by`);
- an **expected secret doesn't exist yet** → the action that creates it (its `created_with`);
- a **rule fails** that a human action lists as a trigger.

![From a drifted fact to a human action, told once](figures/obligation.svg)

`domain pending` lists them, each with its exact command. The end-of-turn hook makes the agent tell
the person **once**: it remembers what it announced, stays quiet while the problem lasts, and
speaks again only if the problem goes away and comes back. The dashboard shows the same list, with
a copy button.

This replaces the agent "remembering to mention" a pending step in its summary. That only worked
when the agent didn't forget.

## Environments: the model acts on the world

Once the model writes files (`domain sync`) and gates actions, *where* it runs matters. While
preparing this phase, `domain sync` was run from a working copy and rewrote the **live** guide,
because the paths are relative to the real workspace. It was restored from git within a minute.

The fix is an explicit environment: `--apps-root` points the model at a preview tree, where the
model's own folder is the working copy and everything else links to the live tree. Testing and
production are separate, and every tool has to know which one it's working in.

## Two levels, two places

- **Catalog level** (the model alone) runs anywhere, including on GitHub, in about 15 seconds.
- **Live level** (services, root copies, code of the apps) runs only on the server, read-only.

The split was made early for speed. It turned out to be what makes CI possible: the CI job sees
only the repository and runs exactly the catalog level and the tests.

---

Previous: [3. The architecture](03-architecture.md) · Next: [5. Compared with other approaches](05-compared.md)
