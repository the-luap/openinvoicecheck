# Implementation and pilot plan

The first deployment covers one buying organization, direct EUR invoices and a single SEPA account. Route assignments, factoring, multiple recipients and uncertain transactions to the existing exception process. Keep the existing payment and approval process in place throughout the pilot.

## Delivery sequence

| Stage | Owner and deliverable | Acceptance evidence |
| --- | --- | --- |
| P0 · Reference cases | Procurement and finance define orders, expected accounts, delivery, roles and exception handling. | Run [ten reference cases](review/README.md) and agree on the result for each. |
| P1 · Working case | Engineering deploys Compose, PostgreSQL, the web service and versioned evidence. | A clean installation loads sample data. A changed draft invalidates previous checks. A second user can reproduce the decision. |
| P2 · Intake | Operations enables the isolated parser, folder and upload intake. Procurement tests CSV previews. | Valid and invalid invoices, duplicate files, corrupted batches and retries have reproducible results. |
| P3 · Review | Finance checks the order, document, callback, bank record, independent review and external journal. | Repeat RE-1042, test a conflicting IBAN and prove only the matching booked transaction closes the case. |
| P4 · Site readiness | IT establishes HTTPS, OIDC with MFA, role separation, retention, recovery and update controls. | Record and verify [B01–B10](planning/External-checks.md). Review every failed or expired result with its owner. |
| P5 · Observation | One purchasing team and one finance team compare cases with the existing process for four weeks. | Sample standard and exceptional cases. Investigate missed conflicts, unnecessary holds, missing results, callback rate and time to second review by account category. |

P0–P3 have local reference implementations. Site acceptance and the four-week comparison require the operator. Stop the pilot on a missed critical discrepancy. Decide separately whether to enable each connector, support additional invoice types or design ERP enforcement. There is no automatic transition to payment authorization.

## Architecture and invariants

- Python 3.13 and Django 5.2 serve HTML forms and a session API. Keep the [decision function](../oic/policy.py) independent of Django. Only typed findings enter it.
- PostgreSQL stores cases, jobs, encrypted originals and snapshots. Lock the current case on writes. Scope evidence to its versioned draft and reject stale edits. Test simultaneous reservations against PostgreSQL.
- Keep untrusted parsing in a separate networkless container. Bound file sizes, execution and memory. Preserve bytes, validate the visible document separately and retain evidence of adverse results across repeated imports.
- The pilot uses an internal HTTPS entry point, MFA, individual accounts and file-mounted secrets. Restrict outbound access to approved test endpoints. Keep logs free of credentials and invoice content.
- Check worker and parser heartbeats, failed imports, connector freshness and external evidence expiry independently. A recorded note cannot prove connectivity.

## Standards and checks

| Target | How to evaluate |
| --- | --- |
| EN 16931, XRechnung and supported hybrid documents | Run `./checks/validators.sh` against the built parser. Inspect KoSIT and Mustang results and manually compare visible fields. |
| OpenAPI 3.1 | Regenerate `docs/openapi.json` with `python tools/openapi.py` and inspect compatibility changes. |
| OIDC, TLS and least privilege | Test B02, B03 and B05 including denied access and role loss. |
| WCAG 2.2 AA | Run browser checks and the manual [UX protocol](planning/UX.md). |
| Data integrity | Run the application suite, policy matrix, signed checkpoint and isolated recovery test. |
| Experimental ITP profile | Verify the two published examples, local profile tests and independent verifier acceptance separately. |

## Rollout and rollback

Use the [operations guide](Operations.md) to prepare isolated credentials, record a reviewed release, rehearse rollback and import a synthetic order. Agree on support contacts, a maintenance window, backup cadence and recovery objectives. Freeze changes during migration. Test sign-in, permissions, invoice intake, review and journal reconciliation before resuming. Keep the prior images and schema-compatible recovery environment until acceptance. Require explicit organizational approval for external payment controls.
