# Copyright 2026 ACTI-X Project
# SPDX-License-Identifier: Apache-2.0

"""ACTI-X AI Act demo: the transparency and AI literacy obligations of the EU AI Act, recorded as
Open Compliance Lineage.

The app follows the ACTI-X AI Act profile (profiles/ai-act): each obligation of Article 50 and
Article 4 that applies to a module is assessed against a set of criteria, each graded C, MD or NC,
with evidence and metrics. It records that work as Open Compliance Lineage 0.1
(https://opengov.permguard.com/specs/0.1/open-compliance-lineage/), the OpenTelemetry spans Permguard
Admin reads in Open Governance > Open Compliance Lineage:

- the scoping of each module is a `control_assessment` case with one `assess` action per paragraph
  of Article 50, `applies` or `not_applicable`, with who decided and why;
- the assessment of an obligation is a `control_assessment` case, with one obligation to assess and
  one `determine` action per criterion: C is `satisfied`, MD and NC are `other_than_satisfied`, told
  apart by their basis, `minor_deviation` (a basis the profile defines) or `deficiency`; a
  criterion that could not be judged, for want of a test or a record, is `insufficient_information`,
  and one whose threshold nobody set is `parameter_undefined`;
- the thresholds left to the organisation are parameters of the obligation;
- a finding other than satisfied opens a `weakness_identified` case, linked to the finding with
  `caused_by`: an obligation to remediate, an obligation to assess again, and the close;
- continuous improvement is a `scheduled_review` the organisation's calendar calls for, and a
  `significant_change` that calls for an assessment again;
- the evidence and the metrics are documents the app serves, named by each action with their URI and
  SHA-256 digest; the metric a criterion names also travels on its `determine`, in the profile's
  draft `actix.metric.*` attributes.

The modules are ACTI-X's; what the scenario says of them, their functions, scoping, findings and
metrics, is illustrative and is not an assessment of the real modules. Every record is dated relative to the moment the app starts, so the cases show every state
Permguard Admin knows: closed, open, overdue, and an obligation still in readiness before its date of
application. The app serves the profile's catalog, which its records point to by URL and digest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import secrets
import signal
import threading
import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Link, NonRecordingSpan, SpanContext

log = logging.getLogger("acti-x-compliance")

# Where Permguard Admin receives OTLP over gRPC.
OTLP = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:14317")
ORGANIZATION = os.environ.get("OCL_ORGANIZATION_ID", "acti-x-pilot")
ORGANIZATION_NAME = os.environ.get("OCL_ORGANIZATION_NAME", "ACTI-X pilot (demo)")
# Where the app serves its catalog and its evidence, and the URLs its records name: the ones
# Permguard Admin reads them from.
PORT = int(os.environ.get("OCL_CATALOG_PORT", "14390"))
BASE_URL = os.environ.get("OCL_BASE_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
CATALOG_URL = f"{BASE_URL}/ocl-catalog.json"

DAY = 86_400.0


def uuid7() -> str:
    """A UUIDv7: 48 bits of milliseconds, then random bits."""
    value = (int(time.time() * 1000) << 80) | secrets.randbits(80)
    value = (value & ~(0xF << 76)) | (0x7 << 76)
    value = (value & ~(0x3 << 62)) | (0x2 << 62)
    hexed = f"{value:032x}"
    return f"{hexed[:8]}-{hexed[8:12]}-{hexed[12:16]}-{hexed[16:20]}-{hexed[20:]}"


def rfc3339(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# The catalog is the ACTI-X profile's, not the app's: what a person reads of the AI Act and of the
# profile, in every language it carries. The records send ids and references only; Permguard Admin
# knows no law, and reads names, citations, titles and dates of application from it. A record's own
# value wins over the catalog's. The bytes served are the bytes digested, as the file holds them.
CATALOG_FILE = os.environ.get("OCL_CATALOG_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "profiles", "ai-act", "catalog.json"))
with open(CATALOG_FILE, "rb") as catalog_file:
    CATALOG_BYTES = catalog_file.read()
CATALOG = json.loads(CATALOG_BYTES)
CATALOG_DIGEST = "sha256:" + hashlib.sha256(CATALOG_BYTES).hexdigest()

# The evidence the actions name, served next to the catalog: path -> bytes.
EVIDENCE: dict[str, bytes] = {}


def evidence(name: str, document: dict) -> dict:
    """Publishes an evidence document and returns the attributes that name it.

    Every document says it is illustrative: the scenario's facts are not facts about the real modules.
    """
    document = {"illustrative": True} | document
    body = (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    EVIDENCE[f"/evidence/{name}.json"] = body
    return {"ocl.evidence.ref": f"{BASE_URL}/evidence/{name}.json", "ocl.evidence.digest": "sha256:" + hashlib.sha256(body).hexdigest()}


# The metrics the profile names, one per criterion at most (profiles/ai-act, Metrics).
PROFILE_METRICS = {"ai_disclosure_rate", "marking_detection_rate", "disclosure_rate", "training_coverage", "average_assessment_score"}


def metric_attributes(metric: dict) -> dict:
    """The profile's draft `actix.metric.*` attributes of one metric: OCL 0.1 has none of its own."""
    attributes = {"actix.metric.id": metric["metric"], "actix.metric.value": float(metric["value"])}
    threshold = metric.get("threshold", metric.get("target"))
    if threshold is not None:
        attributes["actix.metric.threshold"] = float(threshold)
    for part in ("numerator", "denominator"):
        if part in metric:
            attributes[f"actix.metric.{part}"] = int(metric[part])
    return attributes


def metrics_report(name: str, subject: str, period: tuple[float, float], metrics: list[dict], note: str, carry: bool = True) -> dict:
    """A metrics report, named as evidence; the metric the profile names also travels as attributes."""
    proof = evidence(
        name,
        {
            "kind": "metrics_report",
            "subject": subject,
            "period": {"from": rfc3339(period[0]), "to": rfc3339(period[1])},
            "metrics": metrics,
            "note": note,
        },
    )
    named = [metric for metric in metrics if metric["metric"] in PROFILE_METRICS]
    return proof | (metric_attributes(named[0]) if named and carry else {})


class Handler(BaseHTTPRequestHandler):
    """Serves the catalog and the evidence, and nothing else."""

    def do_GET(self) -> None:  # noqa: N802 - the name http.server calls
        path = urllib.parse.urlsplit(self.path).path
        body = CATALOG_BYTES if path == "/ocl-catalog.json" else EVIDENCE.get(path)
        if body is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - http.server's signature
        log.debug("http: " + format, *args)


# The law as the records cite it: the consolidated text of 27 July 2026.
AI_ACT = {"ocl.law.id": "eu-ai-act", "ocl.law.version": "2026-07-27", "ocl.law.celex": "32024R1689"}
# The ACTI-X profile: the rows the obligations also evidence, the deadlines the law does not set.
PROFILE = "std:acti-x-ai-act"


def provision(article: str, paragraph: str | None, key: str) -> dict:
    """The AI Act provision an obligation cites, and the obligation of the profile it also evidences."""
    return AI_ACT | {"ocl.law.article": article} | ({"ocl.law.paragraph": paragraph} if paragraph else {}) | {"ocl.law.supports": [f"{PROFILE}#{key}"]}


class Counted(SpanExporter):
    """An exporter that counts the spans its delegate failed to export, so the app can say so."""

    def __init__(self, delegate: SpanExporter, recorder: "Recorder") -> None:
        self.delegate = delegate
        self.recorder = recorder

    def export(self, spans) -> SpanExportResult:
        result = self.delegate.export(spans)
        if result is not SpanExportResult.SUCCESS:
            self.recorder.failed += len(spans)
        return result

    def shutdown(self) -> None:
        self.delegate.shutdown()

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return self.delegate.force_flush(timeout_millis)


@dataclass
class Case:
    id: str
    context: SpanContext
    subject: str


class Recorder:
    """Writes the spans of Open Compliance Lineage: a trigger per case, its children by time."""

    def __init__(self, console: bool = False, exporter: SpanExporter | None = None) -> None:
        resource = Resource.create(
            {
                "service.name": "acti-x-compliance-demo",
                "ocl.version": "0.1",
                "ocl.organization.id": ORGANIZATION,
                "ocl.organization.name": ORGANIZATION_NAME,
                "ocl.catalog.url": CATALOG_URL,
                "ocl.catalog.digest": CATALOG_DIGEST,
            }
        )
        self.provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
        self.failed = 0
        if exporter is not None:
            self.provider.add_span_processor(SimpleSpanProcessor(exporter))
        elif console:
            self.provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        else:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

            self.provider.add_span_processor(BatchSpanProcessor(Counted(OTLPSpanExporter(endpoint=OTLP, insecure=True), self)))
        self.tracer = self.provider.get_tracer("acti-x.compliance")
        self.spans = 0

    @staticmethod
    def nanos(at: float) -> int:
        return int(at * 1_000_000_000)

    def trigger(self, kind: str, subject: tuple[str, str], start: float, aware: float, name: str | None = None, caused_by: SpanContext | None = None) -> Case:
        """Opens a case: the trigger's end is the moment the organisation became aware."""
        case_id = uuid7()
        subject_id, subject_name = subject
        attributes = {
            "ocl.span.kind": "trigger",
            "ocl.case.id": case_id,
            "ocl.trigger.type": kind,
            "ocl.subject.id": subject_id,
            "ocl.subject.type": "ai_system",
            "ocl.subject.name": subject_name,
        } | ({"ocl.trigger.name": name} if name else {})
        links = [Link(caused_by, {"ogs.link.relation": "caused_by"})] if caused_by else []
        span = self.tracer.start_span("ocl.trigger", start_time=self.nanos(start), links=links, attributes=attributes)
        span.end(end_time=self.nanos(aware))
        self.spans += 1
        return Case(case_id, span.get_span_context(), subject_id)

    def record(self, case: Case, kind: str, at: float, attributes: dict) -> SpanContext:
        """One record of `case`, at `at` seconds: a child of its trigger, ending when it happened."""
        span = self.tracer.start_span(
            f"ocl.{kind}",
            context=trace.set_span_in_context(NonRecordingSpan(case.context)),
            start_time=self.nanos(at),
            attributes={"ocl.span.kind": kind, "ocl.case.id": case.id} | attributes,
        )
        span.end(end_time=self.nanos(at))
        self.spans += 1
        return span.get_span_context()

    def obligation(self, case: Case, at: float, ident: str, name: str, action: str, law: dict, role: str, due: float | str | None, **more) -> None:
        attributes = {
            "ocl.obligation.id": ident,
            "ocl.obligation.name": name,
            "ocl.obligation.action": action,
            "ocl.party.role": role,
            "ocl.obligation.anchor": "awareness",
            "ocl.obligation.owner": "compliance-office",
        } | law
        if due is not None:
            attributes["ocl.obligation.due"] = due if isinstance(due, str) else rfc3339(due)
        self.record(case, "obligation", at, attributes | more)

    def action(self, case: Case, at: float, obligation: str, kind: str, actor: tuple[str, str], **more) -> SpanContext:
        actor_id, role = actor
        attributes = {"ocl.obligation.id": obligation, "ocl.action.kind": kind, "ocl.actor.id": actor_id, "ocl.actor.role": role}
        return self.record(case, "action", at, attributes | more)

    def determine(self, case: Case, at: float, obligation: str, objective: str, grade: str, method: list[str], proof: dict, actor: tuple[str, str]) -> SpanContext:
        """One criterion of the profile, graded C, MD or NC.

        C is `satisfied`; MD and NC are both `other_than_satisfied`, told apart by their basis
        (GRADES). A finding is not a state: the obligation to assess is met by assessing.
        """
        finding = {"ocl.assessment.finding": "satisfied"} if grade == "C" else {
            "ocl.assessment.finding": "other_than_satisfied",
            "ocl.assessment.finding_basis": GRADES[grade][0],
        }
        return self.action(case, at, obligation, "determine", actor, **{"ocl.control.objective": objective, "ocl.assessment.method": method} | finding | proof)

    def close(self, case: Case, at: float, actor: str, state: str = "closed") -> None:
        self.record(case, "close", at, {"ocl.case.state": state, "ocl.actor.id": actor})


# The profile's grades other than C, as the basis of an `other_than_satisfied` finding, and as a
# person reads them. `minor_deviation` is a basis the profile defines; `insufficient_information` is
# OCL's own: the criterion could not be judged, for want of a test or a record.
GRADES = {
    "MD": ("minor_deviation", "MD finding"),
    "NC": ("deficiency", "NC finding"),
    "INSUFFICIENT": ("insufficient_information", "Insufficient information"),
}

# Who acts: pseudonymous ids the organisation can resolve, never names.
ASSESSOR = ("assessor-5c2e", "compliance_assessor")
PRODUCT_OWNER = ("product-owner-a91d", "product_owner")
ML_ENGINEER = ("ml-engineer-0e47", "ml_engineer")
EDITOR = ("editor-3b70", "threat_map_editor")
SOC_LEAD = ("soc-lead-2d81", "soc_lead")
TRAINING_LEAD = ("training-lead-61c4", "training_lead")

# The ACTI-X modules the scenario assesses. What the scenario says of them, their functions, scoping,
# findings and metrics, is illustrative: it shows what the records look like, and is not an
# assessment of the real modules.
INVESTIGATION = ("acti-x-incident-investigation", "Incident investigation assistant")
THREAT_MAP = ("acti-x-cyber-threat-map", "Public cyber threat map")
BOT_DETECTION = ("acti-x-bot-detection", "Bot detection and application monitoring")
AUTHORIZATION = ("acti-x-authorization", "Authorization, policy as code")
LITERACY = ("acti-x-ai-literacy", "AI literacy programme (all modules)")


@dataclass
class Row:
    """An obligation of the profile: the obligation to assess it, its provision, its criteria."""

    key: str
    citation: str
    ident: str
    name: str
    law: dict
    role: str
    criteria: dict[str, str]


ROWS = {
    "50.1": Row("50.1", "50(1)", "ai-act-50-1", "Assess the interaction disclosure", provision("50", "1", "50.1") | {"ocl.law.citation": "50(1), 50(5)"}, "provider",
                {"a": "Art. 50(1) Disclosure", "b": "Art. 50(1) Timing", "c": "Art. 50(1) Accessibility"}),
    "50.2": Row("50.2", "50(2)", "ai-act-50-2", "Assess the marking of synthetic outputs", provision("50", "2", "50.2"), "provider",
                {"a": "Art. 50(2) Machine-readable marking", "b": "Art. 50(2) Detectability", "c": "Art. 50(2) Robustness"}),
    "50.3": Row("50.3", "50(3)", "ai-act-50-3", "Assess the information on emotion recognition", provision("50", "3", "50.3"), "deployer",
                {"a": "Art. 50(3) Information", "b": "Art. 50(3) Data protection"}),
    "50.4": Row("50.4", "50(4)", "ai-act-50-4", "Assess the deep fake and public-interest text disclosure", provision("50", "4", "50.4"), "deployer",
                {"a": "Art. 50(4) Deep fake disclosure", "b": "Art. 50(4) Public-interest text"}),
    "4": Row("4", "4", "ai-act-4", "Assess the AI literacy measures", provision("4", "1", "4"), "provider",
             {"a": "Art. 4 Literacy measures", "b": "Art. 4 Context fit", "c": "Art. 4 Records"}),
}


class Scenario:
    """The compliance work of the ACTI-X pilot, dated in days from `now`."""

    def __init__(self, recorder: Recorder, now: float) -> None:
        self.r = recorder
        self.now = now

    def day(self, days: float) -> float:
        return self.now + days * DAY

    def assessment(self, subject: tuple[str, str], row: Row, start: int, due: int, **more) -> Case:
        """Opens the `control_assessment` case of one row: the trigger and the obligation to assess."""
        case = self.r.trigger("control_assessment", subject, self.day(start), self.day(start), name=f"Article {row.citation} assessment")
        self.r.obligation(
            case, self.day(start) + 60, row.ident, row.name, "determine", row.law, row.role, self.day(due),
            **{"ocl.obligation.due_basis": f"{PROFILE}#assessment", "ocl.obligation.recurrence": "P1Y", "ocl.obligation.anchor": "scheduled_start"} | more,
        )
        return case

    def weakness(self, subject: tuple[str, str], row: Row, criterion: str, grade: str, finding: SpanContext, found: int, due: float | str, due_basis: str | None, owner: str) -> Case:
        """Opens the `weakness_identified` case an MD or NC finding calls for, linked to the finding.

        Its remediation has an owner, a deadline and, once done, the new evidence that closes the gap.
        """
        case = self.r.trigger("weakness_identified", subject, self.day(found), self.day(found) + 300, name=f"{GRADES[grade][1]}: {row.criteria[criterion]}", caused_by=finding)
        basis = {"ocl.obligation.due_basis": due_basis} if due_basis else {}
        self.r.obligation(case, self.day(found) + 600, f"{row.ident}-remediate", f"Remediate {row.criteria[criterion]}", "remediate", row.law, row.role, due,
                          **basis | {"ocl.obligation.owner": owner})
        return case

    def reassessment(self, case: Case, row: Row, criterion: str, at: int, due: float | str) -> None:
        self.r.obligation(case, self.day(at), f"{row.ident}-reassess", f"Assess {row.criteria[criterion]} again", "determine", row.law, row.role, due,
                          **{"ocl.obligation.due_basis": f"{PROFILE}#reassessment"})

    def run(self) -> None:
        self.scoping()
        self.interaction_disclosure()
        self.investigation_marking()
        self.threat_map_marking()
        self.public_interest_text()
        self.ai_literacy()

    def scoping(self) -> None:
        """Article 50 scoping: for each module, which of the four functions it performs, and so which
        paragraph applies and to which role.

        The organisation decides which obligations apply, and the decision is a record: an `assess`
        action per paragraph, `applies` or `not_applicable`, with who decided and why.
        """
        questions = {
            "1": ("50.1", "provider", "Does the system interact directly with people, such as a chatbot?"),
            "2": ("50.2", "provider", "Does it generate synthetic audio, image, video or text?"),
            "3": ("50.3", "deployer", "Does it recognise emotions or categorise people by biometric data?"),
            "4": ("50.4", "deployer", "Does it produce deep fakes or AI-generated text on matters of public interest?"),
        }
        # Why a paragraph applies, or why not: the reasoning is the evidence of the decision.
        answers = {
            INVESTIGATION: {
                "1": (True, "Analysts question the LLM-powered assistant in a chat."),
                "2": (True, "It writes investigation summaries and reports: synthetic text."),
                "3": (False, "It does not process biometric data."),
                "4": (False, "Its reports stay within the SOC; nothing is published to inform the public."),
            },
            THREAT_MAP: {
                "1": (False, "Visitors browse the map and read its summaries; they do not interact with an AI system. "
                             "The map shows an AI notice anyway, as a design choice, and labels its AI-generated summaries under 50(4)."),
                "2": (True, "It generates the threat summaries it publishes: synthetic text."),
                "3": (False, "It does not process biometric data."),
                "4": (True, "Its AI-generated summaries are published to inform the public on cyber threats, a matter of public interest. It publishes no deep fakes."),
            },
            BOT_DETECTION: {
                "1": (False, "It works on traffic; nobody interacts with it."),
                "2": (False, "It scores sessions; it generates no content."),
                "3": (False, "It tells bots from people by behavioural signals of a session; it neither infers emotions nor assigns people to categories by biometric data."),
                "4": (False, "It publishes nothing."),
            },
            AUTHORIZATION: {
                "1": (False, "It decides access requests from applications; nobody interacts with it."),
                "2": (False, "Its anomaly detection scores access patterns; it generates no content."),
                "3": (False, "It does not process biometric data."),
                "4": (False, "It publishes nothing."),
            },
        }
        for subject, answer in answers.items():
            case = self.r.trigger("control_assessment", subject, self.day(-65), self.day(-65), name="Article 50 scoping")
            for paragraph, (row, role, question) in questions.items():
                ident = f"ai-act-50-{paragraph}-scope"
                self.r.obligation(case, self.day(-65) + 60, ident, f"Determine whether Article 50({paragraph}) applies", "assess", provision("50", paragraph, row), role,
                                  self.day(-51), **{"ocl.obligation.due_basis": f"{PROFILE}#scoping", "ocl.obligation.anchor": "scheduled_start"})
                applies, reasoning = answer[paragraph]
                record = {"kind": "scoping_decision", "module": subject[1], "question": question, "answer": "yes" if applies else "no", "reasoning": reasoning}
                self.r.action(case, self.day(-62), ident, "assess", ASSESSOR,
                              **{"ocl.action.result": "applies" if applies else "not_applicable"} | evidence(f"{subject[0].removeprefix('acti-x-')}/scoping-50-{paragraph}", record))
            self.r.close(case, self.day(-62), ASSESSOR[0])

    def interaction_disclosure(self) -> None:
        """Art. 50(1) and 50(5), on the incident investigation assistant: an accessibility finding
        still being remediated, and a quarterly review."""
        row = ROWS["50.1"]
        case = self.assessment(INVESTIGATION, row, start=-45, due=-15)
        self.r.determine(case, self.day(-30), row.ident, row.criteria["a"], "C", ["examine", "test"],
                         metrics_report("investigation/disclosure-rate-2026-q3", INVESTIGATION[0], (self.day(-120), self.day(-31)),
                                        [{"metric": "ai_disclosure_rate", "value": 0.996, "target": 0.99, "numerator": 4_812, "denominator": 4_831,
                                          "definition": "investigation sessions in which the analyst was told at first contact that they are dealing with AI / all sessions"}],
                                        "Measured from the assistant's telemetry, in the web console and in the chat integration."), ASSESSOR)
        self.r.determine(case, self.day(-30), row.ident, row.criteria["b"], "C", ["examine", "test"],
                         evidence("investigation/disclosure-notice-v3", {"kind": "notice", "text": "You are working with an AI assistant. Check its findings before acting on them.",
                                                                         "shown": "before the first answer, in the console header and in the first message"}), ASSESSOR)
        # No test with users who have accessibility needs was done: the criterion cannot be judged.
        # (The profile does not grade Accessibility yet: an open item of the profile, not of the module.)
        weak = self.r.determine(case, self.day(-30), row.ident, row.criteria["c"], "INSUFFICIENT", ["examine"],
                                evidence("investigation/usability-test-records", {"kind": "usability_test_records", "sessions": 24, "sessions_with_accessibility_needs": 0,
                                                                                  "finding": "The notice was seen and understood in 24 of 24 sessions, none with users who have accessibility needs; no accessibility conformance report: the criterion cannot be judged yet."}), ASSESSOR)
        self.r.close(case, self.day(-28), ASSESSOR[0])
        # Remediate within the normal planning cycle, 60 days by the profile. Still open.
        weakness = self.weakness(INVESTIGATION, row, "c", "INSUFFICIENT", weak, found=-30, due=self.day(30), due_basis=f"{PROFILE}#remediation-md", owner="ux-team")
        self.reassessment(weakness, row, "c", at=-30, due=self.day(40))
        # C feeds continuous improvement: the quarterly review of the monitoring,
        # then the new version of the compliance record, with what caused it and who approved it.
        review = self.r.trigger("scheduled_review", INVESTIGATION, self.day(-7), self.day(-7), name="Quarterly transparency review")
        cycle = {"ocl.obligation.anchor": "scheduled_start", "ocl.obligation.recurrence": "P3M", "ocl.obligation.due_basis": f"{PROFILE}#monitoring"}
        self.r.obligation(review, self.day(-7) + 60, f"{row.ident}-review", "Review the monitoring of the disclosure", "review", row.law, row.role, self.day(7), **cycle)
        self.r.obligation(review, self.day(-7) + 60, f"{row.ident}-record", "Update the compliance record", "record", row.law, row.role, self.day(14), **cycle)
        report = metrics_report("investigation/disclosure-rate-2026-q4", INVESTIGATION[0], (self.day(-37), self.day(-7)),
                                [{"metric": "ai_disclosure_rate", "value": 0.998, "target": 0.99, "numerator": 1_790, "denominator": 1_794}],
                                "No change to the notice or the console since the last assessment; no drift alarm.")
        self.r.action(review, self.day(-5), f"{row.ident}-review", "review", PRODUCT_OWNER, **{"ocl.action.result": "confirmed"} | report)
        self.r.action(review, self.day(-4), f"{row.ident}-record", "record", ASSESSOR,
                      **evidence("investigation/compliance-record-v4", {"kind": "compliance_record", "version": 4, "caused_by": "scheduled review, quarterly",
                                                                        "reassessed": [], "changed": "nothing", "approved_by": PRODUCT_OWNER[0]}))
        self.r.close(review, self.day(-4), PRODUCT_OWNER[0])

    def investigation_marking(self) -> None:
        """Art. 50(2), on the incident investigation assistant: assumed placed on the market before
        2 August 2026, so Article 111(4) gives it until 2 December 2026. Its
        assessment has just started."""
        row = ROWS["50.2"]
        # The record's date of application wins over the catalog's for this system.
        legacy = {"ocl.law.applies_from": "2026-12-02T00:00:00Z",
                  "ocl.obligation.parameter": "Detection threshold", "ocl.obligation.parameter_value": "0.95"}
        self.assessment(INVESTIGATION, row, start=-3, due=4, **legacy)

    def threat_map_marking(self) -> None:
        """Art. 50(2), on the public cyber threat map: summaries exported to the feed lose their
        mark (MD), fixed and assessed again; robustness never tested, its remediation overdue."""
        row = ROWS["50.2"]
        threshold = {"ocl.obligation.parameter": "Detection threshold", "ocl.obligation.parameter_value": "0.95"}
        case = self.assessment(THREAT_MAP, row, start=-40, due=-12, **threshold)
        md = self.r.determine(case, self.day(-25), row.ident, row.criteria["a"], "MD", ["examine", "test"],
                              evidence("threat-map/marking-spec", {"kind": "specification", "marking": ["schema.org/CreativeWork with an AI-generated flag in the page", "provenance manifest in the JSON feed"],
                                                                   "channels_marked": ["web page", "JSON feed"], "channels_not_marked": ["RSS feed"]}), ASSESSOR)
        self.r.determine(case, self.day(-25), row.ident, row.criteria["b"], "C", ["test"],
                         metrics_report("threat-map/detection-rate-baseline", THREAT_MAP[0], (self.day(-32), self.day(-26)),
                                        [{"metric": "marking_detection_rate", "value": 0.97, "threshold": 0.95, "numerator": 970, "denominator": 1_000,
                                          "definition": "marked summaries the detector recognised as AI-generated / marked summaries tested"}],
                                        "Web page and JSON feed only: the RSS feed carries no mark yet."), ASSESSOR)
        # No test of the marks against common edits was done: the criterion cannot be judged.
        undefined = self.r.determine(case, self.day(-25), row.ident, row.criteria["c"], "INSUFFICIENT", ["examine"],
                                     evidence("threat-map/robustness-review", {"kind": "review", "finding": "No test of the marks against copying, re-publishing or scraping; the criterion cannot be judged yet."}), ASSESSOR)
        self.r.close(case, self.day(-24), ASSESSOR[0])
        fix = self.weakness(THREAT_MAP, row, "a", "MD", md, found=-25, due=self.day(35), due_basis=f"{PROFILE}#remediation-md", owner="threat-map-team")
        self.reassessment(fix, row, "a", at=-25, due=self.day(45))
        self.r.action(fix, self.day(-6), f"{row.ident}-remediate", "remediate", ML_ENGINEER,
                      **evidence("threat-map/feed-marking-release", {"kind": "change", "change": "RSS items carry the AI-generated flag and a link to the provenance manifest."}))
        self.r.determine(fix, self.day(-2), f"{row.ident}-reassess", row.criteria["a"], "C", ["test"],
                         metrics_report("threat-map/marking-coverage-v2", THREAT_MAP[0], (self.day(-5), self.day(-3)),
                                        [{"metric": "marking_coverage", "value": 1.0, "numerator": 1_500, "denominator": 1_500,
                                          "definition": "summaries carrying a machine-readable mark / summaries, over every channel"}],
                                        "Same test set as the baseline, with 500 RSS items added."), ASSESSOR)
        self.r.close(fix, self.day(-1), ASSESSOR[0])
        # The organisation's own rule gives 21 days for an ungraded finding on a public channel. Not done: overdue.
        robust = self.weakness(THREAT_MAP, row, "c", "INSUFFICIENT", undefined, found=-25, due=self.day(-4), due_basis=f"org:{ORGANIZATION}#public-channel-21d", owner="threat-map-team")
        self.reassessment(robust, row, "c", at=-25, due=self.day(6))

    def public_interest_text(self) -> None:
        """Art. 50(4), on the public cyber threat map: AI-generated summaries without editorial
        records (MD), remediated and closed; then a new summarisation model calls for assessing again."""
        row = ROWS["50.4"]
        case = self.assessment(THREAT_MAP, row, start=-60, due=-30)
        # Art. 50(4) Deep fake disclosure is not determined: the map publishes no deep fakes, as its scoping records.
        md = self.r.determine(case, self.day(-45), row.ident, row.criteria["b"], "MD", ["examine"],
                              metrics_report("threat-map/public-interest-disclosure", THREAT_MAP[0], (self.day(-90), self.day(-46)),
                                             [{"metric": "disclosure_rate", "value": 0.7, "target": 1.0, "numerator": 28, "denominator": 40,
                                               "definition": "published AI-generated summaries with a disclosure, or a recorded human review and editor / published AI-generated summaries"}],
                                             "12 of 40 summaries were published without a disclosure and without a review record: the editorial exemption cannot be shown."), ASSESSOR)
        self.r.close(case, self.day(-44), ASSESSOR[0])
        fix = self.weakness(THREAT_MAP, row, "b", "MD", md, found=-45, due=self.day(15), due_basis=f"{PROFILE}#remediation-md", owner="threat-map-editorial")
        self.reassessment(fix, row, "b", at=-45, due=self.day(25))
        self.r.action(fix, self.day(-20), f"{row.ident}-remediate", "remediate", EDITOR,
                      **evidence("threat-map/editorial-register", {"kind": "procedure", "change": "Every AI-generated summary is published with the AI-generated label, or recorded with its reviewing editor first."}))
        self.r.determine(fix, self.day(-10), f"{row.ident}-reassess", row.criteria["b"], "C", ["examine"],
                         metrics_report("threat-map/public-interest-disclosure-2", THREAT_MAP[0], (self.day(-19), self.day(-11)),
                                        [{"metric": "disclosure_rate", "value": 1.0, "target": 1.0, "numerator": 40, "denominator": 40}],
                                        "40 of 40 sampled summaries carry a disclosure or a review record."), ASSESSOR)
        self.r.close(fix, self.day(-9), ASSESSOR[0])
        change = self.r.trigger("significant_change", THREAT_MAP, self.day(-5), self.day(-5), name="New summarisation model for the threat map")
        self.r.obligation(change, self.day(-5) + 60, f"{row.ident}-reassess", "Assess the public-interest text disclosure again after the change", "determine", row.law, row.role, self.day(25),
                          **{"ocl.obligation.due_basis": f"{PROFILE}#change"})

    def ai_literacy(self) -> None:
        """Art. 4: no role-specific training for the analysts using the incident investigation
        assistant, an NC still open; the assistant stays in use under an interim measure."""
        row = ROWS["4"]
        # The "target set by the organisation" for the average score is a parameter of the obligation.
        target = {"ocl.obligation.parameter": "Average assessment score target", "ocl.obligation.parameter_value": "70/100"}
        case = self.assessment(LITERACY, row, start=-35, due=-5, **target)
        self.r.determine(case, self.day(-14), row.ident, row.criteria["a"], "C", ["examine", "interview"],
                         evidence("literacy/programme-2026", {"kind": "programme", "modules": ["AI basics", "Limits and risks of the ACTI-X modules", "Human oversight in practice"],
                                                              "roles": ["SOC analyst", "developer", "threat map editor", "manager"]}), ASSESSOR)
        # The score meets the target, and still the measures do not fit one context: NC.
        nc = self.r.determine(case, self.day(-14), row.ident, row.criteria["b"], "NC", ["examine", "interview"],
                              metrics_report("literacy/assessment-results-2026", LITERACY[0], (self.day(-300), self.day(-15)),
                                             [{"metric": "average_assessment_score", "value": 78.4, "target": 70, "scale": "0-100", "sample": 113}],
                                             "The programme says nothing of the incident investigation assistant: its analysts are not trained on its limits, such as invented indicators. "
                                             "Art. 4 asks for measures, not a level: the score shows the programme works, it is not a level guaranteed to anyone."), ASSESSOR)
        self.r.determine(case, self.day(-14), row.ident, row.criteria["c"], "C", ["examine"],
                         metrics_report("literacy/training-records-2026", LITERACY[0], (self.day(-300), self.day(-15)),
                                        [{"metric": "training_coverage", "value": 0.87, "numerator": 113, "denominator": 130,
                                          "definition": "staff operating or using the AI systems who completed the training / all of them"}],
                                        "Every person is recorded, trained or not: the records are complete, the coverage is not."), TRAINING_LEAD)
        self.r.close(case, self.day(-13), ASSESSOR[0])
        fix = self.weakness(LITERACY, row, "b", "NC", nc, found=-14, due=self.day(16), due_basis=f"{PROFILE}#remediation-nc", owner="training-team")
        self.reassessment(fix, row, "b", at=-14, due=self.day(26))
        # An NC is urgent: whether the system can safely stay in use until the gap is closed is a
        # decision someone attests, accepting the risk with an interim measure.
        self.r.obligation(fix, self.day(-14) + 900, f"{row.ident}-continued-use", "Decide whether the incident investigation assistant stays in use until its analysts are trained",
                          "attest", row.law, row.role, self.day(-12), **{"ocl.obligation.due_basis": f"{PROFILE}#nc-continued-use", "ocl.obligation.owner": "soc-lead"})
        self.r.action(fix, self.day(-13), f"{row.ident}-continued-use", "attest", SOC_LEAD,
                      **{"ocl.action.result": "risk_accepted"} | evidence("literacy/continued-use-decision", {
                          "kind": "decision", "decision": "The incident investigation assistant stays in use.",
                          "interim_measure": "A senior analyst reviews every finding of the assistant before it is acted on, until the analysts complete the new module."}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--console", action="store_true", help="print the spans instead of sending them, and exit")
    parser.add_argument("--no-serve", action="store_true", help="send the spans and exit, without serving the catalog and the evidence")
    parser.add_argument("--write-catalog", metavar="PATH", help="write the catalog to PATH and exit")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if arguments.write_catalog:
        with open(arguments.write_catalog, "wb") as file:
            file.write(CATALOG_BYTES)
        log.info("catalog written to %s (%s)", arguments.write_catalog, CATALOG_DIGEST)
        return

    recorder = Recorder(console=arguments.console)
    Scenario(recorder, time.time()).run()
    recorder.provider.shutdown()
    if recorder.failed:
        log.error("%d of %d spans could not be sent to %s: is Permguard Admin receiving OTLP there?", recorder.failed, recorder.spans, OTLP)
        raise SystemExit(1)
    target = "the console" if arguments.console else OTLP
    log.info("%d spans of organisation %s sent to %s, catalog %s (%s)", recorder.spans, ORGANIZATION, target, CATALOG_URL, CATALOG_DIGEST)
    if arguments.console or arguments.no_serve:
        return

    # Permguard Admin reads the catalog and the evidence by URL: keep serving them.
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    log.info("serving the catalog and %d evidence documents on %s; Ctrl+C to stop", len(EVIDENCE), BASE_URL)
    try:
        threading.Thread(target=server.serve_forever, name="http", daemon=True).start()
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
