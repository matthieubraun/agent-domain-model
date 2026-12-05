"""The ontology layer: modules, inheritance, the compiled JSON Schema, modularity."""
import shutil
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from support import DOMAIN
from ontology import Schema, SchemaError

MODULES = DOMAIN / "modules"


class TheOntology(unittest.TestCase):
    def setUp(self):
        self.schema = Schema()

    def test_modules_load_core_first(self):
        self.assertEqual(["core", "webapps"], self.schema.modules)

    def test_an_app_inherits_project_and_thing(self):
        slots = self.schema.classes["App"].slots
        for name in ("id", "sources", "status", "repository", "slug", "endpoint"):
            self.assertIn(name, slots)
        self.assertEqual(["App", "Project", "Thing"], self.schema.lineage("App"))

    def test_families_scope_the_ids(self):
        self.assertEqual("Project", self.schema.family("App"))
        self.assertEqual("Resource", self.schema.family("DataStore"))

    def test_the_compiled_json_schema_is_valid(self):
        js = self.schema.json_schema()
        Draft202012Validator.check_schema(js)
        self.assertIn("App", js["properties"])
        self.assertNotIn("Thing", js["properties"])  # abstract: never written as such
        self.assertEqual("string", js["$defs"]["Service"]["properties"]["runs_as"]["type"])  # a reference
        self.assertEqual("#/$defs/Service", js["$defs"]["App"]["properties"]["service"]["$ref"])  # written inside


class Modularity(unittest.TestCase):
    """A new domain is a new folder; the core is not touched."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(MODULES / "core", self.tmp / "core", ignore=shutil.ignore_patterns("__pycache__"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def module(self, text: str) -> None:
        (self.tmp / "work").mkdir()
        (self.tmp / "work" / "schema.yaml").write_text(text, encoding="utf-8")

    def test_a_new_domain_extends_the_core_alone(self):
        self.module("""
id: https://example.org/work
name: work
imports: [linkml:types, ../core/schema]
classes:
  Report:
    is_a: Project
    attributes:
      cadence: {range: Cadence, required: true}
enums:
  Cadence: {permissible_values: {monthly: {}, weekly: {}}}
""")
        schema = Schema(self.tmp)
        self.assertEqual(["core", "work"], schema.modules)
        self.assertIn("status", schema.classes["Report"].slots)  # from the core, for free

    def test_a_module_sees_only_what_it_imports(self):
        self.module("""
id: https://example.org/work
name: work
classes:
  Report:
    is_a: Project
""")
        with self.assertRaises(SchemaError):
            Schema(self.tmp)

    def test_keys_outside_the_subset_are_refused(self):
        self.module("""
id: https://example.org/work
name: work
imports: [linkml:types, ../core/schema]
slots: {}
""")
        with self.assertRaises(SchemaError):
            Schema(self.tmp)
