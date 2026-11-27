# ACTI-X AI Act profile

Status: draft 0.1.

This profile is ACTI-X's layer over [Open Compliance Lineage 0.1](https://opengov.permguard.com/specs/0.1/open-compliance-lineage/) (OCL).
OCL, the core, says how a case, an obligation, an action and its evidence are recorded, on standard OpenTelemetry, and decides no law.
This profile decides the law for two obligations of the EU AI Act: transparency, Article 50, and AI literacy, Article 4.
It says which of them an AI system carries, how each is assessed, which grades a finding takes, which deadlines apply and which metrics are kept, so that any tool reading OpenTelemetry can follow the assessment, its remediation and its continuous improvement.

The conformity assessment stays with the organisation.
The profile makes its trail verifiable: every decision carries its actor, every finding its method, every piece of evidence its digest, every remediation its owner and due.

## Identity

| Item       | Value                                                                                        |
| ---------- | -------------------------------------------------------------------------------------------- |
| Profile id | `std:acti-x-ai-act`, cited in `ocl.law.supports` and `ocl.obligation.due_basis`              |
| Version    | `0.1-draft`                                                                                  |
| Law        | `eu-ai-act`, CELEX `32024R1689`, consolidated text of 27 July 2026                           |
| Catalog    | [`catalog.json`](catalog.json): names, citations, titles and dates of application, en and it |
| Core       | Open Compliance Lineage 0.1                                                                  |
| Extension  | `actix.metric.*`, draft (see Metrics)                                                        |

A producer that follows the profile serves `catalog.json` as it is, and names it on its resource with `ocl.catalog.url` and `ocl.catalog.digest`.
The tools then show the law's names and citations from the catalog, and know no law themselves.

## Scoping

Before anything is assessed, the organisation decides, for each AI system, whether the AI Act applies to it yet, and which of the four functions of Article 50 it performs.

The first question is Article 2(8): the Regulation does not apply to research, testing or development before an AI system is placed on the market or put into service, though testing in real-world conditions is covered.
A system in that phase is recorded as such, and is scoped again when it is placed on the market or put into service.

| Paragraph | Question                                                                       | Role     |
| --------- | ------------------------------------------------------------------------------ | -------- |
| 50(1)     | Does the system interact directly with people, such as a chatbot?              | provider |
| 50(2)     | Does it generate synthetic audio, image, video or text?                        | provider |
| 50(3)     | Does it recognise emotions or categorise people by biometric data?             | deployer |
| 50(4)     | Does it produce deep fakes or AI-generated text on matters of public interest? | deployer |

The profile records the decision, not just its outcome: a `control_assessment` case named `Article 50 scoping`, one obligation per paragraph, `ai-act-50-<n>-scope` with `ocl.obligation.action` = `assess`.
Each is met by an `assess` action, `ocl.action.result` = `applies` or `not_applicable`, with its actor and the question, answer and reasoning as evidence.
The decision may be taken by a person or by a tool; either way it is recorded, with who or what took it.
A paragraph that applies is then assessed; one that does not is shown as assessed not applicable, with who decided it and why.
Article 4 applies to every AI system the organisation provides or deploys, and needs no scoping by function.

## Obligations

Each obligation is assessed as one obligation to assess, `ocl.obligation.action` = `determine`, and each criterion as one `determine` action.

| Key    | Provision    | Role     | `ocl.obligation.id` | Criteria, in `ocl.control.objective`                                 | Evidence                                                 | Metric                                          |
| ------ | ------------ | -------- | ------------------- | -------------------------------------------------------------------- | -------------------------------------------------------- | ----------------------------------------------- |
| `50.1` | 50(1), 50(5) | provider | `ai-act-50-1`       | `Art. 50(1) Disclosure`, `Timing`, `Accessibility`                   | user disclosure notice; interface and usability tests    | `ai_disclosure_rate`                            |
| `50.2` | 50(2)        | provider | `ai-act-50-2`       | `Art. 50(2) Machine-readable marking`, `Detectability`, `Robustness` | content marking specification; detection tests           | `marking_detection_rate`                        |
| `50.3` | 50(3)        | deployer | `ai-act-50-3`       | `Art. 50(3) Information`, `Data protection`                          | notice to exposed persons; DPIA                          |                                                 |
| `50.4` | 50(4)        | deployer | `ai-act-50-4`       | `Art. 50(4) Deep fake disclosure`, `Public-interest text`            | disclosure labels; editorial review records              | `disclosure_rate`                               |
| `4`    | 4(1)         | both     | `ai-act-4`          | `Art. 4 Literacy measures`, `Context fit`, `Records`                 | literacy programme; training records; assessment results | `training_coverage`, `average_assessment_score` |

Every criterion's objective names its article, as `Art. 50(1) Timing`.
Every obligation carries `ocl.law.id` `eu-ai-act`, its article and paragraph, `ocl.law.version` `2026-07-27`, `ocl.party.role`, and `ocl.law.supports` = `std:acti-x-ai-act#<key>`.
`50.1` also carries `ocl.law.citation` `50(1), 50(5)`, since 50(5) sets when and how the information is given.
Article 4 falls on providers and deployers alike: each records it with its own role.
For 50(2), 50(4) and 50(5), adherence to the Commission's Code of Practice on transparency of AI-generated content, published on 10 June 2026 and confirmed by the Commission and the AI Board as an adequate voluntary tool, is evidence in its own right; labels may use the EU icons it introduces.
An organisation that complies by other means records the evidence that its measures are adequate.
A criterion whose subject the system does not produce, deep fake disclosure for a system that publishes no deep fakes, is not determined: the system's scoping records why.

Article 50 applies from 2 August 2026 and Article 4 from 2 February 2025, as the catalog records.
A system placed on the market before 2 August 2026 that falls under 50(2) records `ocl.law.applies_from` = `2026-12-02T00:00:00Z`, as Article 111(4) gives it until then.
The record's value wins over the catalog's, and before that date a tool shows the obligation as readiness.

## Cases

| Trigger               | Opened when                                                     | What it holds                                                               |
| --------------------- | --------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `control_assessment`  | the scoping or an assessment is scheduled to start              | the obligations to assess, one action per paragraph or criterion, the close |
| `weakness_identified` | a finding is other than satisfied                               | `remediate`, an obligation to assess again, the close                       |
| `scheduled_review`    | the monitoring cycle comes round                                | a `review` of the monitoring and a `record` of the new compliance record    |
| `significant_change`  | a model or data update, a drift alarm, a new purpose or context | an obligation to assess the affected obligations again                      |

A `weakness_identified` trigger links to the `determine` that found the weakness, with `ogs.link.relation` = `caused_by`.
`ocl.subject.id` is the AI system, `ocl.subject.type` `ai_system`.

## Grades

| Grade                                        | `ocl.assessment.finding` | `ocl.assessment.finding_basis` |
| -------------------------------------------- | ------------------------ | ------------------------------ |
| C                                            | `satisfied`              |                                |
| MD, minor deviation                          | `other_than_satisfied`   | `minor_deviation`              |
| NC, the requirement is not met               | `other_than_satisfied`   | `deficiency`                   |
| not judged: no test or record to judge it by | `other_than_satisfied`   | `insufficient_information`     |
| not judged: its threshold has no value       | `other_than_satisfied`   | `parameter_undefined`          |

`minor_deviation` is a basis the profile defines; OCL lets a profile add one.
The grade is the assessor's: a test result or a metric is evidence for it, not the grade itself.
`ocl.assessment.method` says how: `examine`, `interview`, `test`.
A finding is not a state: the obligation to assess is met when the assessment is done by its due, whatever it found.
A tool never turns the grades into a verdict or a score.

## Parameters

The thresholds the organisation sets are parameters of the obligation to assess.
They are the organisation's targets, not the law's: Article 4 in particular asks for measures, not for any level of AI literacy.

| Key    | `ocl.obligation.parameter`        | Example `ocl.obligation.parameter_value` |
| ------ | --------------------------------- | ---------------------------------------- |
| `50.2` | `Detection threshold`             | `0.95`                                   |
| `4`    | `Average assessment score target` | `70/100`                                 |

A criterion that depends on a parameter with no value is graded `parameter_undefined`.

## Deadlines

The law sets no deadline for these assessments; the profile proposes these, cited in `ocl.obligation.due_basis`.
They are drafts, to be agreed before an organisation relies on them.
An organisation may set its own instead, under `org:<its id>#<rule>`, and the tools count it apart from the profile's.

| `ocl.obligation.due_basis`           | Rule (proposed)                                                                           | Recurrence |
| ------------------------------------ | ----------------------------------------------------------------------------------------- | ---------- |
| `std:acti-x-ai-act#scoping`          | decide which paragraphs of Article 50 apply within 14 days                                |            |
| `std:acti-x-ai-act#assessment`       | assess each obligation within 30 days of the scheduled start                              | `P1Y`      |
| `std:acti-x-ai-act#remediation-nc`   | remediate an NC within 30 days of the finding                                             |            |
| `std:acti-x-ai-act#nc-continued-use` | after an NC, decide within 2 days whether the system stays in use until the gap is closed |            |
| `std:acti-x-ai-act#remediation-md`   | remediate an MD, or a criterion not judged, within 60 days                                |            |
| `std:acti-x-ai-act#reassessment`     | assess again within 10 days of the remediation's due                                      |            |
| `std:acti-x-ai-act#monitoring`       | review the monitoring and update the record within 14 days                                | `P3M`      |
| `std:acti-x-ai-act#change`           | assess the affected obligations again within 30 days of a change                          |            |

Every remediation names its owner in `ocl.obligation.owner`, a team or a pseudonymous id.
Keeping a system in use while an NC is open is an accepted risk: an `attest` action, `ocl.action.result` = `risk_accepted`, by the person who accepts it, with the interim measure as evidence.
Where the law sets the date, as Article 111(4) does, the due is the law's and carries no `due_basis`.

## Exemptions

Article 50 exempts some uses: an AI system obvious from the context in 50(1), an assistive function for standard editing in 50(2), uses authorised by law to fight crime, a text under human review and editorial responsibility in 50(4).
An organisation relying on one records an `assess` action on the obligation with `ocl.action.result` = `not_applicable`, its actor, and the reasoning as evidence.
The obligation then shows as assessed not applicable, with who decided it and why.

## Metrics

OCL 0.1 has no attribute for a metric.
The profile carries each metric twice: in a metrics report named as evidence, by URI and digest, and on the `determine` it supports, in these draft attributes.

| Attribute                  | Type   | Meaning                                      |
| -------------------------- | ------ | -------------------------------------------- |
| `actix.metric.id`          | String | the metric, one of those in Obligations      |
| `actix.metric.value`       | Double | its value: a share from 0 to 1, or a score   |
| `actix.metric.threshold`   | Double | the threshold or target it is judged against |
| `actix.metric.numerator`   | Int    | for a share, what was counted                |
| `actix.metric.denominator` | Int    | for a share, out of how many                 |

The attributes let a tool chart a metric across assessments; the report remains the evidence.
OCL receivers keep attributes they do not define, so the records stay valid OCL.

## Organisations and personal data

Each provider or deployer records its own obligations, under its own `ocl.organization.id`; one organisation never records actions in another's case.
Actors are pseudonymous ids, which remain personal data: the organisation that resolves them keeps the key.
Training and assessment results reach the records as aggregates (coverage, average score), never per person.
Evidence documents are referenced by URI and digest; who may open them, and for how long they are kept, is the organisation's to set.

## Continuous improvement

| Step               | Recorded as                                                          |
| ------------------ | -------------------------------------------------------------------- |
| Monitor the system | the metrics reports of each `scheduled_review`                       |
| Detect changes     | a `significant_change` case                                          |
| Review and improve | the `review` action, with its actor and result                       |
| Update the record  | the `record` action, naming the new version of the compliance record |

## Open items

- `Art. 50(1) Accessibility` and `Art. 50(2) Robustness` have no C/MD/NC grading yet; until the profile defines one, the assessor grades them by judgement, with method and evidence.
- The deadlines are proposals.
- The `actix.metric.*` attributes are a draft extension of OCL.

## Example

[`demo/ai-act-transparency`](../../demo/ai-act-transparency/) is a producer of this profile: four ACTI-X modules with invented findings, sent as traces to an OpenTelemetry receiver.
