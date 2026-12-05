"""The live layer, on a fake workspace: a temporary folder and home, a fake command runner."""
import shutil
import tempfile
import unittest
from pathlib import Path

from support import base_docs, entry, validate


def fake_run(active="active", sudo=""):
    def run(cmd, cwd=None):
        if cmd[:3] == ["sudo", "-n", "-l"]:
            return 0, sudo
        if cmd[0] == "systemctl":
            return 0, active + "\n"
        return 1, ""
    return run


class Live(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.ws, self.home = self.root / "ws", self.root / "home"
        self.ws.mkdir()
        self.home.mkdir()
        self.installed = self.root / "deploy-budget"
        self.write("budget/deploy/deploy-budget", "v1\n")
        self.installed.write_text("v1\n")
        self.write("notes/frontend/icons.ts", "export const ICONS = {\n  book: A,\n  wallet: B,\n  home: C,\n  leaf: D,\n};\n")
        self.write("AGENTS.md", "<!-- domain:apps-table -->\n<!-- /domain:apps-table -->\n<!-- domain:rule-list -->\n<!-- /domain:rule-list -->\n")

    def tearDown(self):
        shutil.rmtree(self.root)

    def docs(self):
        docs = base_docs()
        entry(docs, "InstalledCopy", "copy-budget-deploy")["target"] = str(self.installed)
        return docs

    def run_live(self, docs=None, **context):
        context = {"apps_root": self.ws, "home": self.home, "run": fake_run(), "user": "someone", **context}
        return validate(docs or self.docs(), live=True, **context)

    def found(self, report, rule, subject, words=""):
        return any(f.rule == rule and f.subject == subject and words in f.message for f in report.findings)

    def write(self, relative: str, text: str) -> Path:
        path = self.ws / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_drifted_copy_calls_for_its_human_action(self):
        self.write("budget/deploy/deploy-budget", "v2\n")
        report = self.run_live()
        self.assertTrue(self.found(report, "installed-copy-in-sync", "InstalledCopy:copy-budget-deploy",
                                   "sudo bash ops/install-root-copies.sh"))
        self.installed.write_text("v2\n")
        self.assertFalse(self.found(self.run_live(), "installed-copy-in-sync", "InstalledCopy:copy-budget-deploy"))

    def test_a_stopped_service_is_a_warning(self):
        report = self.run_live(run=fake_run(active="inactive"))
        self.assertIn("service-running", report.rules("warning"))
        self.assertNotIn("service-running", report.rules("error"))

    def test_the_icons_in_the_code_are_the_models(self):
        self.assertFalse(self.found(self.run_live(), "enum-copies-match", "EnumCopy:icons-notes-frontend"))
        self.write("notes/frontend/icons.ts", "const ICONS = {\n  book: A,\n  wallet: B,\n  home: C,\n  rocket: R,\n};\n")
        report = self.run_live()
        self.assertTrue(self.found(report, "enum-copies-match", "EnumCopy:icons-notes-frontend", "lacks: leaf"))
        self.assertTrue(self.found(report, "enum-copies-match", "EnumCopy:icons-notes-frontend", "has more: rocket"))

    def test_a_python_list_is_read_too(self):
        import sys
        from ontology import Model
        Model()
        read = sys.modules["checks_core"].code_list
        self.assertEqual(["a", "b"], read('import os\nICONS = {"a", "b"}\n', "ICONS", ".py"))
        self.assertEqual(["a", "b"], read('ICONS: dict = {"a": 1, "b": 2}\n', "ICONS", ".py"))
        self.assertIsNone(read("OTHER = []\n", "ICONS", ".py"))

    def test_a_guide_edited_by_hand_is_caught(self):
        report = self.run_live()
        self.assertTrue(self.found(report, "generated-views-in-sync", "Guide:guide-workspace", "domain sync"))

    def test_sudo_must_allow_exactly_the_listed_commands(self):
        sudo = "User agent may run the following commands:\n    (root) NOPASSWD: /usr/local/sbin/publish-app, /usr/bin/apt\n"
        report = self.run_live(run=fake_run(sudo=sudo), user="agent")
        self.assertTrue(self.found(report, "sudo-allowlist", "Account:agent", "/usr/bin/apt"))

    def test_a_cited_source_must_exist(self):
        docs = self.docs()
        entry(docs, "App", "notes")["sources"] = ["notes/README.md:3"]
        self.assertTrue(self.found(self.run_live(docs), "sources-exist", "App:notes", "not found"))
        self.write("notes/README.md", "one\n")
        self.assertTrue(self.found(self.run_live(docs), "sources-exist", "App:notes", "only 1 lines"))


if __name__ == "__main__":
    unittest.main()
