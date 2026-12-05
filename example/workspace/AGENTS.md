# Workspace guide (example)

You work in this folder. The facts, the rules and the actions live in the domain model: run
`domain` to validate it, `domain rules --for <app>` before changing an app, `domain can <action>
<entry>` before a risky action, and `domain pending` to see what a human must do. Cite rules by
their code (R12); never restate them here.

## Apps

<!-- domain:apps-table -->
| App | Port | Service | Data |
|---|---|---|---|
| **Budget** | 8000 | `budget` (system) | private |
| **Notes** | 8101 | `notes` (user) | personal |
| **Recipes** (planned) | 8102 | `recipes` (user) | — |
<!-- /domain:apps-table -->

## Rules

<!-- domain:rule-list -->
**Core**
- R01 🔒 The agent cannot read private data
- R02 ⚙️ No agent account reads private data
- R03 🔒 Root only through the allowed commands
- R04 ⚙️ An agent never has root
- R05 ⚙️ Nothing the agent can edit runs as root
- R06 ⚙️ A changed frozen copy waits for its reinstall
- R07 ⚙️ A human root action has its exact command
- R08 ⚙️ Never a secret's value in a file
- R09 ⚙️ Every secret says who created it
- R10 ⚙️ A gated action runs only if the model allows it
- R11 ⚙️ Declare first, then create
- R12 ⚙️ A human is asked when the model requires it, once
- R13 ⚙️ Repositories committed and pushed
- R14 📝 Never a force-push or a deleted repository
- R15 📝 Invented test data
- R16 ⚙️ Cited sources exist
- R17 ⚙️ Generated parts of the guides are up to date
- R18 ⚙️ Guides cite only rules that exist
- R19 ⚙️ An installed guide is identical to its original
- R20 ⚙️ A list repeated in the code is the model's

**Web apps**
- R21 📐 An app listens on the loopback
- R22 📐 An icon from a closed list
- R23 ⚙️ User services on ports 8100-8199
- R24 ⚙️ One port per service
- R25 ⚙️ Private data ⇒ a system service under its own account
- R26 ⚙️ The hosting says how the app runs
- R27 ⚙️ Declared services run
- R28 📝 Tests pass before a deploy
<!-- /domain:rule-list -->
