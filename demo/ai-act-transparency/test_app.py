# Copyright 2026 ACTI-X Project
# SPDX-License-Identifier: Apache-2.0

"""Checks the demo's records against the rules of Open Compliance Lineage 0.1 it relies on.

Run with `python -m unittest` from this directory. The full JSON Schema check is in the README.
"""

import json
import re
import time
import unittest
from collections import defaultdict

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import app

ACTION_KINDS = {"assess", "review", "notify", "inform", "remediate", "record", "attest", "escalate", "determine"}
UUID7 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


class ScenarioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        exporter = InMemorySpanExporter()
        recorder = app.Recorder(exporter=exporter)
        cls.now = time.time()
        app.Scenario(recorder, cls.now).run()
        recorder.provider.shutdown()
        cls.spans = exporter.get_finished_spans()
        cls.by_id = {span.context.span_id: span for span in cls.spans}
        cls.cases = defaultdict(list)
        for span in cls.spans:
            cls.cases[span.attributes["ocl.case.id"]].append(span)

    def test_resource_names_the_organisation_and_the_catalog(self) -> None:
        resource = self.spans[0].resource.attributes
        self.assertEqual(resource["ocl.version"], "0.1")
        self.assertEqual(resource["ocl.organization.id"], app.ORGANIZATION)
        self.assertEqual(resource["ocl.catalog.digest"], app.CATALOG_DIGEST)

    def test_every_case_has_one_trigger_and_a_uuid7(self) -> None:
        # 4 scoping cases, 5 assessments (one just started), 5 weaknesses, a review and a change.
        self.assertEqual(len(self.cases), 16)
        for case_id, spans in self.cases.items():
            self.assertRegex(case_id, UUID7)
            triggers = [s for s in spans if s.attributes["ocl.span.kind"] == "trigger"]
            self.assertEqual(len(triggers), 1, case_id)
            for span in spans:
                if span is not triggers[0]:
                    self.assertEqual(span.parent.span_id, triggers[0].context.span_id)

    def test_every_action_meets_an_obligation_of_its_case(self) -> None:
        for spans in self.cases.values():
            obligations = {s.attributes["ocl.obligation.id"] for s in spans if s.attributes["ocl.span.kind"] == "obligation"}
            for span in spans:
                if span.attributes["ocl.span.kind"] == "action":
                    self.assertIn(span.attributes["ocl.action.kind"], ACTION_KINDS)
                    self.assertIn(span.attributes["ocl.obligation.id"], obligations)

    def test_findings_follow_the_profile_grades(self) -> None:
        determines = [s for s in self.spans if s.attributes.get("ocl.action.kind") == "determine"]
        # 50(1): 3 criteria; 50(2) on the threat map: 3; 50(4): public-interest text only, the map
        # publishes no deep fakes; 4: 3; and two assessments again after remediation. 50(3) applies to
        # no module.
        self.assertEqual(len(determines), 12)
        bases = {"minor_deviation", "deficiency", "insufficient_information"}
        for span in determines:
            finding = span.attributes["ocl.assessment.finding"]
            self.assertIn(finding, {"satisfied", "other_than_satisfied"})
            self.assertTrue(span.attributes["ocl.control.objective"])
            if finding == "satisfied":
                self.assertNotIn("ocl.assessment.finding_basis", span.attributes)
            else:
                self.assertIn(span.attributes["ocl.assessment.finding_basis"], bases)

    def test_each_weakness_is_caused_by_a_finding_other_than_satisfied(self) -> None:
        weaknesses = [s for s in self.spans if s.attributes.get("ocl.trigger.type") == "weakness_identified"]
        self.assertEqual(len(weaknesses), 5)
        for trigger in weaknesses:
            self.assertEqual(len(trigger.links), 1)
            self.assertEqual(trigger.links[0].attributes["ogs.link.relation"], "caused_by")
            finding = self.by_id[trigger.links[0].context.span_id]
            self.assertEqual(finding.attributes["ocl.assessment.finding"], "other_than_satisfied")
        findings = [s for s in self.spans if s.attributes.get("ocl.assessment.finding") == "other_than_satisfied" and s.attributes["ocl.obligation.id"] in {r.ident for r in app.ROWS.values()}]
        self.assertEqual(len(findings), len(weaknesses))

    def test_every_cited_provision_is_in_the_catalog(self) -> None:
        catalog = json.loads(app.CATALOG_BYTES)
        for span in self.spans:
            if span.attributes["ocl.span.kind"] != "obligation":
                continue
            law = catalog["laws"][span.attributes["ocl.law.id"]]
            key = ".".join(span.attributes[k] for k in ("ocl.law.article", "ocl.law.paragraph") if k in span.attributes)
            self.assertIn(key, law["provisions"])
            for reference in span.attributes["ocl.law.supports"]:
                profile, key = reference.split("#")
                self.assertIn(key, catalog["laws"][profile]["provisions"])

    def test_the_scenario_shows_every_state(self) -> None:
        closed = {s.attributes["ocl.case.id"] for s in self.spans if s.attributes["ocl.span.kind"] == "close"}
        self.assertEqual(len(closed), 11)
        performed = {(s.attributes["ocl.case.id"], s.attributes["ocl.obligation.id"]) for s in self.spans if s.attributes["ocl.span.kind"] == "action"}
        overdue = [
            s for s in self.spans
            if s.attributes["ocl.span.kind"] == "obligation"
            and (s.attributes["ocl.case.id"], s.attributes["ocl.obligation.id"]) not in performed
            and s.attributes.get("ocl.obligation.due", "9999") < app.rfc3339(self.now)
        ]
        self.assertEqual([s.attributes["ocl.obligation.id"] for s in overdue], ["ai-act-50-2-remediate"])

    def test_scoping_records_who_decided_which_paragraph_applies(self) -> None:
        assessed = [s for s in self.spans if s.attributes.get("ocl.action.kind") == "assess"]
        self.assertEqual(len(assessed), 16)
        results = [s.attributes["ocl.action.result"] for s in assessed]
        self.assertEqual(results.count("applies"), 4)
        self.assertEqual(results.count("not_applicable"), 12)
        for span in assessed:
            self.assertTrue(span.attributes["ocl.actor.id"])
            self.assertIn("ocl.evidence.ref", span.attributes)

    def test_every_remediation_has_an_owner_and_a_due(self) -> None:
        remediations = [s for s in self.spans if s.attributes.get("ocl.obligation.action") == "remediate"]
        self.assertEqual(len(remediations), 5)
        for span in remediations:
            self.assertNotEqual(span.attributes["ocl.obligation.owner"], "compliance-office")
            self.assertIn("ocl.obligation.due", span.attributes)

    def test_the_nc_asks_whether_the_system_stays_in_use(self) -> None:
        decided = [s for s in self.spans if s.attributes.get("ocl.obligation.id") == "ai-act-4-continued-use" and s.attributes["ocl.span.kind"] == "action"]
        self.assertEqual(len(decided), 1)
        # Staying in use with the gap open is an accepted risk, attested by someone (OCL `attest`).
        self.assertEqual(decided[0].attributes["ocl.action.kind"], "attest")
        self.assertEqual(decided[0].attributes["ocl.action.result"], "risk_accepted")

    def test_every_record_passes_the_ocl_schema(self) -> None:
        """The OCL JSON Schema, when a copy is at hand (OCL_SCHEMA): every span in its logical form."""
        import os
        path = os.environ.get("OCL_SCHEMA")
        if not path:
            self.skipTest("OCL_SCHEMA not set: the schema is published at opengov.permguard.com")
        import jsonschema
        validator = jsonschema.Draft202012Validator(json.load(open(path)), format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
        for span in self.spans:
            record = {
                "resource": dict(span.resource.attributes),
                "name": span.name,
                "status_code": span.status.status_code.name,
                "attributes": {k: list(v) if isinstance(v, tuple) else v for k, v in span.attributes.items()},
            }
            self.assertEqual([e.message for e in validator.iter_errors(record)], [], span.name)

    def test_metrics_the_profile_names_travel_as_attributes(self) -> None:
        carried = [s for s in self.spans if "actix.metric.id" in s.attributes]
        self.assertEqual(len(carried), 7)
        for span in carried:
            self.assertIn(span.attributes["actix.metric.id"], app.PROFILE_METRICS)
            self.assertIsInstance(span.attributes["actix.metric.value"], float)
            self.assertIn("ocl.evidence.ref", span.attributes)

    def test_dues_come_from_the_profile_or_the_organisation(self) -> None:
        for span in self.spans:
            basis = span.attributes.get("ocl.obligation.due_basis")
            if basis:
                self.assertTrue(basis.startswith((app.PROFILE + "#", f"org:{app.ORGANIZATION}#")), basis)

    def test_evidence_digests_match_the_served_bytes(self) -> None:
        for span in self.spans:
            ref = span.attributes.get("ocl.evidence.ref")
            if ref:
                body = app.EVIDENCE[ref.removeprefix(app.BASE_URL)]
                self.assertEqual(span.attributes["ocl.evidence.digest"], "sha256:" + app.hashlib.sha256(body).hexdigest())


if __name__ == "__main__":
    unittest.main()
