# Invoice review and the ITP pilot

## 1. What the buyer needs to establish

A document contains claims about the issuer, the business transaction and where money should go. Check each against a source established independently of the current message. OIC targets one direct supplier, one buyer per installation, EUR and one account. The buyer keeps payment authority in its existing systems.

| Situation | Evidence to obtain |
| --- | --- |
| First invoice, unknown supplier | Procurement checks the legal entity, contract, delivery and contact independently. |
| Known supplier, first account | Confirm the exact IBAN in an independent contract or through a controlled callback. |
| Known account | Check explicit approval, evidence of prior payment and the current bank result. |
| Changed account | Call a previously verified contact, repeat the bank check and require a second reviewer. |

A forwarded email, a QR code or a new contact printed on the invoice cannot corroborate the same message. A signed invoice can still describe an undelivered service.

## 2. Identity, channel and account

Procurement starts from the approved purchase order. Resolve legal entity, address and company identifiers using independent registry records. Distinguish the contracting party from similarly named companies. Confirm delivery and the exact amount due. Escalate assignments, partial payments and multiple beneficiaries.

For a new domain, obtain confirmation through an established channel and record the source and effective date. DNS, HTTPS and mail authentication help assess channel control. A domain can publish matching claims about itself. Establish the link to the expected supplier independently.

Normalize and validate the full IBAN, keeping the original for review. Use the expected legal payee from the order for the bank check. Preserve the exact response, time, source and draft. A close match requires investigation. An unavailable response stays open. A mismatch blocks the case. A match alone cannot establish supplier intent.

## 3. Callback procedure

Open the previously verified contact in Procurement. Call through the known switchboard and ask for an authorized billing contact. Ask the contact to state the invoice number, amount, payee and full IBAN without offering suggested values. Record the role and internal reference. Compare all fields to the current draft. Follow [F04 and F05](planning/External-checks.md) on any discrepancy.

Bind the observation to the buyer, supplier, order, invoice digest, payment details and current revision. A different reviewer examines the final draft and bank display. A master data change requires a separate ERP approval process.

## 4. ITP exchange and verification

The reference design uses the experimental [Core -00](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html) and [Lifecycle -00](https://datatracker.ietf.org/doc/html/draft-martinez-itp-lifecycle-00) drafts. The application implements a [restricted import profile](Connections.md) with configured keys and a signed verifier report. It does not implement a complete network verifier.

### Discovery and trust

In a future network deployment start from a known participant identifier or independently accepted domain. A TXT record under `_itp` and HTTPS metadata under `/.well-known/itp` may point to a signed participant document. Treat discovery as a lead. Check issuer identity, allowed algorithms, key purpose, validity and revocation against locally configured trust anchors. Establish the link between entity and key through accepted identity attestations, a validated domain-control chain or a certificate profile with an unambiguous participant mapping. Self-asserted names are insufficient.

### Evidence expected from a verifier

| Step | Check |
| --- | --- |
| 1 | Enforce size limits, strict JSON, unique keys, JWS structure and critical headers. |
| 2 | Check participant documents and issuer, seller and buyer identities. Accept direct invoices only in this pilot. |
| 3 | Verify signatures over the received bytes with the intended algorithm, key and role. |
| 4 | Recompute the original file digest and compare signed fields with the actual document and payment details. |
| 5 | Verify transparency receipts and inclusion evidence. Distinguish unavailable evidence from a demonstrated conflict. |
| 6 | Check supporting evidence and additional document versions. Identify missing mandatory proofs. |
| 7 | Detect duplicate envelopes and duplicate business invoices while permitting fresh evidence on a redelivery. |
| 8 | Check signed status history. Escalate corrections, contradictory states and assignments. |

The pilot verifies configured issuer and report signatures and the report binding locally. Report freshness and the age of the key binding are separate checks. Invalid evidence remains adverse across alternative file submissions. A private bank attestation would need a recognized issuer, exact account, payee identifier, current validity and revocation checks. The current import profile provides no positive account attestation. Delivery may continue through existing channels. Access to an external portal is unnecessary for ordinary file intake.

## 5. Self-hosted architecture

A Django service handles the UI and session API. The worker stores encrypted originals and exchanges bounded parser jobs through a spool with a networkless parser. Formal validation covers supported UBL, CII and hybrid inputs. Visual-only PDFs require manual entry. A connector process handles approved pilot connections. One PostgreSQL database stores the business state.

| Record | Purpose |
| --- | --- |
| Source and envelope | Preserve original bytes, digests, intake status and supporting evidence. |
| Purchase and case | Compare a versioned ERP order with a payment draft and the original invoice. |
| Event | Bind a protected snapshot to its actor, action, version and preceding digest. |
| Receipt and reservation | Handle idempotent retries and concurrent attempts in observation mode. |
| Booking and assessment | Reconcile an external journal entry and evaluate a specific review version. |

The [API contract](openapi.json) describes imports, case reads and versioned actions. Authenticate the session and check permissions for each action. Lock current state, reject stale writes, bind evidence to its scope and commit the event with the change. A repeated idempotency key cannot authorize a different request. Retrieve current state after conflicts or replays.

## 6. Decision precedence

| Route | Meaning |
| --- | --- |
| `BLOCKED` | A contradiction, revoked account, invalid signature, required evidence violation or bank mismatch prevents local progression. |
| `CLARIFY` | Missing, ambiguous, stale or incomplete evidence requires a named task. |
| `SECOND_REVIEW` | A first or changed account has the required evidence and needs independent review. |
| `STANDARD` | An approved and previously paid account matches with current checks. |

The pure policy returns reason codes. Domain checks add buyer and formal validation findings. The route describes the local review path. A reservation carries `payment_authorized: false`. Only a matching booked journal entry closes the observed case.

## 7. Deployment boundaries

Separate the internal web endpoint, parser, database, connectors and independently protected backups. Keep test and pilot keys separate. Each participating organization controls which issuers and services it trusts. The [operations guide](Operations.md) covers identity, recovery and upgrades. Review outbound disclosure and service costs before enabling any connection.

## 8. Acceptance

Run the [reference tests](review/README.md), exercise the synthetic callback and journal cases and rehearse a restore. Check expiry, duplicate submissions, changed drafts, lost permissions, simultaneous reservations and negative evidence. Require independent provider acceptance and a monitored comparison with the current process before extending the pilot. See the [implementation plan](Implementation.md).
