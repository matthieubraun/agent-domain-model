"""The catalog layer: the example catalog is valid, and every way of breaking it is caught."""
import unittest

from support import base_docs, entry, validate
from ontology import Model


class TheExampleCatalog(unittest.TestCase):
    def test_is_valid(self):
        report = Model().validate()
        self.assertEqual([], [(f.rule, f.subject, f.message) for f in report.findings])

    def test_the_exemption_is_used(self):
        self.assertIn("notes-link-origin-unknown", [e.id for _, e in Model().validate().exempted])

    def test_a_service_reads_the_data_of_its_app(self):
        model = Model()
        model.validate()
        self.assertIn("agent", model.catalog.find("notes-db")[0].derived["readable_by"])
        self.assertIn("budget", model.catalog.find("budget-db")[0].derived["readable_by"])


class MustFail(unittest.TestCase):
    """Each test breaks one fact on purpose and expects the rule that guards it."""

    def fails(self, mutate, rule: str, severity: str = "error"):
        docs = base_docs()
        mutate(docs)
        report = validate(docs)
        self.assertIn(rule, report.rules(severity),
                      msg="\n".join(f"{f.rule} {f.subject} {f.message}" for f in report.findings))
        return report

    # --- form (the schema)

    def test_unknown_icon(self):
        self.fails(lambda d: entry(d, "App", "notes").update(icon="rocket"), "schema")

    def test_a_secret_with_its_value(self):
        self.fails(lambda d: entry(d, "Secret", "budget-password").update(value="whatever"), "schema")

    def test_listening_beyond_loopback(self):
        self.fails(lambda d: entry(d, "App", "notes")["endpoint"].update(bind="0.0.0.0"), "schema")

    # --- identity and references

    def test_a_broken_reference_stops_the_rules(self):
        report = self.fails(lambda d: entry(d, "App", "notes")["service"].update(runs_as="nobody"), "references")
        self.assertEqual([], report.ran)  # no reasoning on broken data

    def test_two_entries_with_one_id(self):
        self.fails(lambda d: d["domain/catalog/infra.yaml"]["Account"].append(
            {"id": "agent", "system": "github", "privilege": "user"}), "ids-unique")

    # --- private data, by inference

    def test_private_data_in_an_app_run_by_the_agent(self):
        report = self.fails(lambda d: entry(d, "DataStore", "notes-db").update(sensitivity="private"),
                            "private-data-not-agent-readable")
        self.assertIn("private-data-own-account", report.rules("error"))

    # --- the example module

    def test_a_user_service_outside_its_ports(self):
        self.fails(lambda d: entry(d, "App", "notes")["endpoint"].update(port=9000), "user-app-port-range")

    def test_two_apps_on_one_port(self):
        self.fails(lambda d: entry(d, "App", "notes")["endpoint"].update(port=8000), "ports-unique")

    def test_a_service_of_the_wrong_scope(self):
        self.fails(lambda d: entry(d, "App", "notes")["service"].update(scope="system"), "hosting-consistent")

    # --- actions, copies, secrets

    def test_an_agent_action_as_root(self):
        self.fails(lambda d: entry(d, "Action", "deploy-app").update(privilege="root"), "agent-no-root")

    def test_a_root_copy_installed_by_the_agent(self):
        self.fails(lambda d: entry(d, "InstalledCopy", "copy-budget-deploy").update(installed_by="deploy-app"),
                   "installed-copy-by-human")

    def test_a_human_root_action_without_its_command(self):
        self.fails(lambda d: entry(d, "Action", "reinstall-root-copies").pop("command"),
                   "human-action-has-command", "warning")

    def test_a_token_in_the_catalog(self):
        self.fails(lambda d: entry(d, "Secret", "budget-password").update(reference="ghp_" + "a1B2" * 9),
                   "no-secret-values")

    def test_a_secret_of_unknown_origin(self):
        self.fails(lambda d: entry(d, "Secret", "budget-password").pop("created_by"), "secret-origin-known", "warning")

    # --- the model about itself

    def test_a_checked_rule_without_its_check(self):
        self.fails(lambda d: d["domain/modules/core/rules.yaml"]["Rule"].append(
            {"id": "made-up", "code": "R99", "label": "x", "statement": "x", "enforcement": "checked"}), "meta")

    def test_an_exception_that_no_longer_applies(self):
        self.fails(lambda d: entry(d, "Secret", "notes-share-link").update(created_by="human"), "meta", "warning")


if __name__ == "__main__":
    unittest.main()
