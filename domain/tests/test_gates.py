"""Governed actions (can), what a human must do (pending), and the hooks that hold them."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from support import base_docs, entry
from ontology import Model
import agent_hooks as hooks

GH = "gh repo " + "create"  # split, so that the whole command never appears in a shell line


def quiet_run(cmd, cwd=None):
    return (0, "active\n") if cmd[0] == "systemctl" else (1, "")


class Can(unittest.TestCase):
    def model(self, mutate=None):
        docs = base_docs()
        if mutate:
            mutate(docs)
        return Model(docs=docs)

    def test_a_valid_app_may_be_deployed_with_its_written_reminders(self):
        v = self.model().can("deploy-app", "notes", live=False)
        self.assertTrue(v.ok)
        self.assertIn("tests-before-deploy", [r.id for r in v.reminders])  # 📝: nothing checks it

    def test_an_error_of_the_app_blocks_it(self):
        v = self.model(lambda d: entry(d, "App", "notes")["endpoint"].update(port=9000)).can("deploy-app", "notes", live=False)
        self.assertFalse(v.ok)
        self.assertIn("user-app-port-range", {f.rule for f in v.blocking})

    def test_an_error_elsewhere_does_not(self):
        v = self.model(lambda d: entry(d, "App", "budget")["service"].update(scope="user")).can("deploy-app", "notes", live=False)
        self.assertTrue(v.ok)

    def test_an_unknown_target_is_refused(self):
        with self.assertRaises(ValueError):
            self.model().can("deploy-app", "ghost", live=False)


class Gates(unittest.TestCase):
    def setUp(self):
        self.model = Model()

    def gates(self, command):
        return hooks.gates(self.model, command)

    def test_the_gates_come_from_the_actions(self):
        self.assertEqual([("deploy-app", "notes", None)], self.gates("cd notes && deploy-app notes"))
        self.assertEqual([("deploy-app", "notes", None)], self.gates("systemctl --user restart notes"))
        self.assertEqual([("create-repo", "recipes", None)], self.gates(f"{GH} me/recipes --private"))
        self.assertEqual([], self.gates("ls -la && git status"))

    def test_a_target_without_an_entry_is_refused(self):
        ((action, target, refusal),) = self.gates("deploy-app ghost")
        self.assertIsNone(action)
        self.assertIn("write its entry first", refusal)

    def test_the_hook_denies_and_explains(self):
        out = hooks.pre(self.model, {"tool_input": {"command": f"{GH} unknown"}})
        self.assertEqual("deny", out["hookSpecificOutput"]["permissionDecision"])
        self.assertIsNone(hooks.pre(self.model, {"tool_input": {"command": "deploy-app notes"}}, live=False))

    def test_the_fast_path_knows_every_pattern(self):
        patterns = hooks.quick_patterns()
        self.assertTrue(any(p.search("deploy-app notes") for p in patterns))
        self.assertFalse(any(p.search("npm test") for p in patterns))
        self.assertEqual("", hooks.main("pre", json.dumps({"tool_input": {"command": "npm test"}})))

    def test_the_edit_hook_validates_the_model_only(self):
        self.assertIsNone(hooks.post(self.model, {"tool_input": {"file_path": "/tmp/notes/README.md"}}))


class Pending(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.state = self.root / "announced.json"
        (self.root / "budget/deploy").mkdir(parents=True)
        (self.root / "budget/deploy/deploy-budget").write_text("new\n")
        self.installed = self.root / "installed"
        self.installed.write_text("old\n")
        self.docs = base_docs()
        entry(self.docs, "InstalledCopy", "copy-budget-deploy")["target"] = str(self.installed)
        entry(self.docs, "Secret", "budget-password")["exists"] = True
        self.ctx = {"apps_root": self.root, "home": self.root, "run": quiet_run, "user": "nobody"}

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_a_drifted_copy_calls_for_its_installer(self):
        (item,) = Model(docs=self.docs).pending(**self.ctx)
        self.assertEqual("reinstall-root-copies", item.action.id)
        self.assertEqual("sudo bash ops/install-root-copies.sh", item.command)

    def test_a_missing_secret_calls_for_the_action_that_makes_it(self):
        self.installed.write_text("new\n")
        entry(self.docs, "Secret", "budget-password")["exists"] = False
        (item,) = Model(docs=self.docs).pending(**self.ctx)
        self.assertEqual("set-app-password", item.action.id)
        self.assertEqual("sudo budget-admin set-password", item.command)  # {slug} filled

    def test_the_stop_hook_tells_once_then_again_only_if_it_comes_back(self):
        stop = lambda data=None: hooks.stop(Model(docs=self.docs), data or {}, state=self.state, **self.ctx)
        first = stop()
        self.assertEqual("block", first["decision"])
        self.assertIn("sudo bash ops/install-root-copies.sh", first["reason"])
        self.assertIsNone(stop())                              # already told
        self.assertIsNone(stop({"stop_hook_active": True}))    # never loops
        self.installed.write_text("new\n")
        self.assertIsNone(stop())                              # resolved: forgotten
        self.installed.write_text("old\n")
        self.assertEqual("block", stop()["decision"])          # back: told again


if __name__ == "__main__":
    unittest.main()
