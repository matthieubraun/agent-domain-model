"""Guides are entries; their generated parts come from the catalog and stay in sync."""
import shutil
import tempfile
import unittest
from pathlib import Path

from support import base_docs, validate
from ontology import VIEWS, Model, rules_for, sync_guides

GUIDE = """# A guide

Hand-written, kept as is.

<!-- domain:rule-list -->
anything old
<!-- /domain:rule-list -->

Hand-written too (R12).
"""


class Views(unittest.TestCase):
    def setUp(self):
        self.model = Model()
        self.ctx = self.model.context()

    def test_the_rule_list_has_every_rule(self):
        text = VIEWS["rule-list"](self.ctx)
        for rule in self.ctx.all("Rule"):
            self.assertIn(f"{rule.get('code')} ", text)

    def test_the_apps_table_has_every_app(self):
        text = VIEWS["apps-table"](self.ctx)
        for name in ("Notes", "Budget", "Recipes"):
            self.assertIn(name, text)

    def test_the_rules_of_an_entry_come_from_its_class_and_its_parts(self):
        notes = {r.id for r in rules_for(self.ctx, self.model.catalog.find("notes")[0])}
        self.assertIn("ports-unique", notes)                      # App
        self.assertIn("never-force-push-or-delete", notes)        # Project, by is_a
        self.assertIn("private-data-not-agent-readable", notes)   # its DataStore


class Guides(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.file = self.ws / "AGENTS.md"
        self.file.write_text(GUIDE, encoding="utf-8")
        self.docs = base_docs()
        self.docs["domain/catalog/infra.yaml"]["Guide"] = [
            {"id": "test-guide", "path": "AGENTS.md", "kind": "agent_guide", "loaded": "always", "views": ["rule-list"]}]

    def tearDown(self):
        shutil.rmtree(self.ws)

    def live(self):
        return validate(self.docs, live=True, apps_root=self.ws, run=lambda cmd, cwd=None: (1, ""))

    def test_sync_writes_only_between_the_markers(self):
        model = Model(docs=self.docs)
        changed = sync_guides(model.context(apps_root=self.ws))
        self.assertEqual(1, len(changed))
        text = self.file.read_text(encoding="utf-8")
        self.assertIn("Hand-written, kept as is.", text)
        self.assertIn("Hand-written too (R12).", text)
        self.assertNotIn("anything old", text)
        self.assertEqual([], sync_guides(model.context(apps_root=self.ws)))  # idempotent

    def test_a_stale_part_and_an_unknown_rule_are_caught(self):
        self.file.write_text(GUIDE.replace("(R12)", "(R98)"), encoding="utf-8")
        report = self.live()
        self.assertIn("generated-views-in-sync", report.rules("error"))
        self.assertIn("guide-rule-refs-exist", report.rules("error"))


if __name__ == "__main__":
    unittest.main()
