# ACTI-X Open Governance

![ACTI-X](https://github.com/ACTI-X/.github/blob/main/images/acti-x-dc.png?raw=true)

Open Governance - Extended ACTI-X Specifications.

## Purpose

This repository holds the ACTI-X profiles of [Open Governance](https://opengov.permguard.com/): how compliance with EU regulation is recorded as OpenTelemetry traces, and shown.

[Open Compliance Lineage](https://opengov.permguard.com/specs/0.1/open-compliance-lineage/) records a compliance process: an assessment, an incident, an exploited vulnerability, a periodic review.
[Open Decision Lineage](https://opengov.permguard.com/specs/0.1/open-decision-lineage/) records the pipelines that turn decisions into intelligence.
Both decide no law.
An ACTI-X profile does: which law applies, which events open which obligations, which deadlines, who must assess and review, which evidence and metrics are kept.

Open Compliance Lineage does not judge compliance; it shows what was recorded.
Every obligation's state is derived from the records, so a missed deadline or an obligation nobody acted on is visible at once, with its full trail.
The conformity assessment stays with the organisation, or with the notified body where the law requires one; the records make its trail verifiable.

## Layers

| Layer    | What it says                                                                                                | Where                                                   |
| -------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Core     | how a case, an obligation, an action and its evidence are recorded, on standard OpenTelemetry; law-agnostic | [opengov.permguard.com](https://opengov.permguard.com/) |
| Profiles | which law applies, which events trigger which obligations, which deadlines, who must assess and review      | [`profiles/`](profiles/)                                |
| Tools    | any OpenTelemetry backend stores the records; a compliance viewer that knows OCL derives their states       | [`demo/`](demo/) produces for them                      |

The core stays neutral, so other initiatives, authorities or sector bodies can write their own profiles on the same foundation, and every profile's records stay readable by the same tools.

## Repository Content

| Path                                                     | Content                                                                                           |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| [`profiles/ai-act/`](profiles/ai-act/)                   | the ACTI-X AI Act profile, transparency (Article 50) and AI literacy (Article 4), and its catalog |
| [`demo/ai-act-transparency/`](demo/ai-act-transparency/) | a Python app that records the profile's work for four ACTI-X modules and sends it as traces       |

## Profiles

| Profile                                  | Law                              | Status    |
| ---------------------------------------- | -------------------------------- | --------- |
| [ACTI-X AI Act](profiles/ai-act/)        | AI Act, Article 50 and Article 4 | draft 0.1 |
| CRA vulnerability and incident reporting | Cyber Resilience Act, Article 14 | proposed  |

The CRA profile would record the staged reports of Article 14, which applies from 11 September 2026: each actively exploited vulnerability in a product the organisation manufactures is a case, with its early warning, notification and final report.
Where its reporting obligations stand would be shown internally, and only in aggregate on the public Cyber Threat Map, so as not to undermine coordinated vulnerability disclosure.

## Decision lineage

Open Decision Lineage observes the pipelines that turn decision logs into STIX objects for the Cyber Threat Map.
Each run of a pipeline is a trace, each step a span, so a STIX object can be followed back to the decisions it came from.
When a detection opens a compliance case, the case's trigger links to the step that detected it, with `caused_by`, and the two lineages join.

## License

The repository is licensed under the [Apache License 2.0](LICENSE); see [NOTICE.md](NOTICE.md) for the copyright, the EU funding statement and third-party attributions.

## Funding

This project has received funding from the European Union’s Digital Europe Programme under Grant Agreement No 101249175.
It is supported by the European Cybersecurity Competence Centre.

![ECCC](https://github.com/ACTI-X/.github/blob/main/images/eccc.png?raw=true)

![CO-FOUNDED](https://github.com/ACTI-X/.github/blob/main/images/co-founded.png?raw=true)

Funded by the European Union.
Views and opinions expressed are however those of the author(s) only and do not necessarily reflect those of the European Union or the European Cybersecurity Competence Centre.
Neither the European Union nor the European Cybersecurity Competence Centre can be held responsible for them.
