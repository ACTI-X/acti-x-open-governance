# AI Act transparency and AI literacy, as Open Compliance Lineage

This demo records the work the [ACTI-X AI Act profile](../../profiles/ai-act/) describes, for four ACTI-X modules, as [Open Compliance Lineage 0.1](https://opengov.permguard.com/specs/0.1/open-compliance-lineage/) (OCL) traces.
It covers the transparency obligations of Article 50 of the AI Act and the AI literacy obligation of Article 4.

Each scoping decision, assessment, finding, remediation and review becomes an OpenTelemetry span, sent over OTLP.
A compliance viewer such as Permguard Admin shows them in Open Governance > Open Compliance Lineage: the cases of each module, the state of each obligation, what is due and what is late.
What the scenario says of the modules, their functions, scoping decisions, findings and metrics, is illustrative: it shows what the records look like, and is not an assessment of the real modules.
Every evidence document the app serves says so, with `"illustrative": true`.
The records are not legal advice, not an audit and not an attestation of compliance: they show what was recorded, against the deadlines recorded.
The articles are those of the consolidated text of the AI Act of 27 July 2026.

## What it records

The demo follows the profile: the scoping of Article 50 for each module, one `control_assessment` case per obligation that applies, one `determine` action per criterion, a `weakness_identified` case for each finding other than satisfied, and a `scheduled_review` or a `significant_change` for continuous improvement.
The app serves the profile's [catalog](../../profiles/ai-act/catalog.json) as it is, and the evidence its records name.

A finding is not a state.
The obligation to assess is met when the assessment is done by its due, whatever it found.
A viewer never shows "compliant" or a score: it shows what was found, what is being done about it, and what is late.

## The scenario

Every record is dated relative to the moment the app starts, so the cases always show the same states.

| Module                                        | Obligation | Role     | What happens                                                                                                                                                                     | Shown                  |
| --------------------------------------------- | ---------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| All four modules                              | scoping    | both     | Who decided which paragraph of Article 50 applies, and why: 4 apply, 12 do not; 50(3) applies to none                                                                            | closed                 |
| Incident investigation assistant              | 50(1)      | provider | Disclosure C, disclosure rate 99.6%; Timing C; Accessibility not judged, no test with users who have accessibility needs: remediation due in 30 days. Quarterly review, recorded | one case open          |
| Incident investigation assistant              | 50(2)      | provider | Assumed on the market before 2 August 2026: applies from 2 December 2026. Assessment just started                                                                                | readiness              |
| Public cyber threat map                       | 50(2)      | provider | The RSS feed carries no mark, MD, fixed and assessed again. Robustness never tested: remediation overdue                                                                         | one obligation overdue |
| Public cyber threat map                       | 50(4)      | deployer | Public-interest text MD, 12 of 40 summaries without disclosure or review record; remediated, assessed again. Then a new model                                                    | one case open          |
| Bot detection, authorization (policy as code) | scoping    |          | No paragraph of Article 50 applies: the reasoning is recorded                                                                                                                    | closed                 |
| AI literacy programme                         | 4          | provider | Literacy measures C; Context fit NC, no training on the investigation assistant; it stays in use, the risk accepted with an interim measure                                      | one case open          |

The scoping of the cyber threat map records why 50(1) does not apply to it: visitors browse, they do not interact with an AI system.
The map still says which content is AI-generated, under 50(4).

## What it shows of the profile

| Profile                                                            | Shown                                                                                                                                       |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Scoping: which functions, which role                               | four modules, 16 decisions with actor and reasoning                                                                                         |
| Criteria of 50(1), 50(2), 50(4) and 4                              | all of them but deep fake disclosure, one `determine` each, with method and evidence                                                        |
| C, MD, NC                                                          | C on 5 criteria, MD on machine-readable marking and public-interest text, NC on context fit                                                 |
| Criteria that could not be judged                                  | accessibility and robustness, no test done: `insufficient_information`                                                                      |
| Evidence                                                           | notice, usability test records, marking specification, detection tests, disclosure records, programme, training records, assessment results |
| Metrics                                                            | AI disclosure rate, marking detection rate, disclosure rate, training coverage, average assessment score                                    |
| Remediation: gap, corrective action, owner, deadline, new evidence | five `weakness_identified` cases; two remediated and closed, two open, one overdue                                                          |
| After an NC: can the system safely remain in use                   | the risk accepted for the incident investigation assistant (`attest`, `risk_accepted`), with its interim measure                            |
| Assessment again after remediation                                 | machine-readable marking and public-interest text, assessed again and found C                                                               |
| Continuous improvement: monitor, review, update the record         | the quarterly review of the investigation assistant, with the new version of its compliance record                                          |
| Continuous improvement: detect changes                             | the threat map's new summarisation model, which calls for assessing 50(4) again                                                             |

Not shown: 50(3), which applies to no module, and deep fake disclosure, since no module publishes deep fakes.
Neither is an MD or NC on 50(1), nor a remediation that fails its assessment again and is repeated; both are records of the same kinds the demo already sends.

## Run it

An OTLP receiver must be listening over gRPC, by default on `127.0.0.1:14317`, where Permguard Admin listens.

```bash
cd demo/ai-act-transparency
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

The app sends 95 spans, then serves the catalog and the evidence on `http://127.0.0.1:14390` until Ctrl+C.
In Permguard Admin, open Open Governance > Open Compliance Lineage, organisation `ACTI-X pilot (demo)`.
The viewer reads the catalog once and keeps it by digest: from then on, the names of the law and of the profile show in English or Italian, following the interface.
Every run opens new cases, so run it once per workspace.

| Option            | Effect                                                                |
| ----------------- | --------------------------------------------------------------------- |
| `--console`       | print the spans instead of sending them, and exit                     |
| `--no-serve`      | send the spans and exit, without serving the catalog and the evidence |
| `--write-catalog` | write the catalog to a file and exit                                  |

| Variable                      | Default                  | Meaning                                       |
| ----------------------------- | ------------------------ | --------------------------------------------- |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://127.0.0.1:14317` | the OTLP receiver, gRPC                       |
| `OCL_ORGANIZATION_ID`         | `acti-x-pilot`           | the organisation the obligations fall on      |
| `OCL_ORGANIZATION_NAME`       | `ACTI-X pilot (demo)`    | its name as a person reads it                 |
| `OCL_CATALOG_PORT`            | `14390`                  | where the catalog and the evidence are served |
| `OCL_BASE_URL`                | `http://127.0.0.1:14390` | the URL the records name for them             |
| `OCL_CATALOG_FILE`            | the profile's            | the catalog to serve                          |

With Docker:

```bash
# from the repository's root: the image carries the profile's catalog
docker build -t acti-x-ocl-demo -f demo/ai-act-transparency/Dockerfile .
docker run --rm -p 127.0.0.1:14390:14390 --add-host host.docker.internal:host-gateway \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://host.docker.internal:14317 acti-x-ocl-demo
```

## Check it

`python -m unittest` checks the records against the rules of OCL and of the profile the demo relies on.
Every action meets an obligation of its case, every module's scoping is recorded with who decided it, every remediation has an owner and a due, every weakness links to its finding, every cited provision is in the catalog, every due comes from the profile or the organisation, and every evidence digest matches the bytes served.
`--console` prints the spans in the form the [OCL JSON Schema](https://opengov.permguard.com/specs/0.1/open-compliance-lineage/schema) checks; all 95 pass it.
