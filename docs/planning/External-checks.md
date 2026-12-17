# External checks and built-in guidance

Open the task ID on a case for the procedure. Record a reference to the independent source, who checked it and the result. Keep sensitive supporting documents in the approved system. A note records an observation. It cannot change a bank response or grant permission to pay.

## Invoice review

| Task | What to do outside the application | How to check |
|---|---|---|
| F01 · Missing order or delivery | Procurement opens the original order and delivery record in the ERP. Compare buyer, supplier, purchase reference, currency and amount due. | Get the responsible person's confirmation, import a new revision and reopen the case. Leave unresolved deliveries open. |
| F02 · New supplier | Procurement checks the legal entity against the signed agreement and an independent registry. Confirm its address and authorized contact. | Match the exact company and direct payee. Escalate an ambiguous name or third-party payee to F09. |
| F03 · Delivery channel | Procurement compares the sender, domain and channel with the contract or a previously confirmed contact. | Record the source and result. Treat unexpected channel changes and missing agreed signatures as exceptions. |
| F04 · First or changed account | Accounts Payable follows the [callback procedure](#f04) using a number from Procurement. | Match all fields to this draft and record discrepancies. |
| F05 · Payee verification | Accounts Payable follows the [bank procedure](#f05) at the point of intended payment. | Keep the exact result, time and reference. No result remains open. |
| F06 · Unclear document | Accounts Payable opens the original in a protected viewer. Compare supplier, payee, amount and full IBAN in every visible and structured version. | Record the comparison. Request a corrected document if validation failed. Preserve the original and report contradictory details through F09. |
| F07 · Second review | A different reviewer opens the current draft and the original bank result independently. Compare the payee, IBAN, amount, reference and payment ID. | Re-enter the details. Stop on any difference or changed version. Separate payment controls still apply in the ERP. |
| F08 · Journal or uncertain handoff | Accounts Payable searches the ERP and bank journal by payment ID and reference before any retry. | Reconcile the payee, full IBAN, amount, currency and unique journal ID. Only a matching booked entry closes the case. Investigate duplicates first. |
| F09 · Discrepancy or suspected fraud | Stop processing in the ERP, preserve the original and contact the internal incident team through its known channel. If already submitted, contact the bank directly. | Record a case reference. Check for related invoices and document the independent resolution before restarting. OIC cannot stop an external transfer. |
| F10 · Master data change | Procurement records the reason, independently verified source and effective date in the ERP. Have another authorized person review the change. | Import a higher revision. Verify the new account and invalidation of old evidence. A single invoice cannot update the supplier record. |

<a id="f04"></a>
## F04 · Callback for an account

1. Open the **Procurement contact** in the approved directory. Use a number established before this invoice. Ignore contact details in the message, its signature and its attachments.
2. Hide the account details. Call the supplier and ask for someone authorized to confirm billing information.
3. Ask them to state the **full IBAN, account holder, amount and invoice number**. Enter their answers without suggesting values.
4. Record the contact role and the reference displayed above the form. Select **Compare details**.

If the contact is unavailable, leave the case open. If the answers differ, stop and follow F09. A match applies to this draft. A changed IBAN needs a fresh callback.

<a id="f05"></a>
## F05 · Check the bank response

1. Open the approved bank portal independently. Use the expected legal payee from the order and the full IBAN from this draft. Confirm the scope before using an optional connected service.
2. Compare the exact name and account returned by the bank. Record the portal reference and the actual result.
3. Reopen the case before second review. If the draft changed or the result expired, repeat the check.

| Result | Next step |
|---|---|
| Match | Continue with any remaining checks. A first account still needs independent evidence. |
| Close match | Clarify the legal entity and spelling independently. |
| No match | Stop. Follow F09 even if a callback succeeded. |
| Check unavailable | Investigate availability and repeat when restored. |
| Awaiting response | Check the original request before retrying. |

## Operations and rollout

| Task | Owner and external action | Acceptance check |
|---|---|---|
| B01 · Host and release | Operations approves a revision, builds both images and records their IDs, dependencies and host capacity. | Run the configuration check and verify service health, isolation and disk alerts. Retain the previous images. |
| B02 · DNS and TLS | IT configures private DNS, TLS and a trusted reverse proxy. Replace inbound forwarding headers and limit uploads. | Validate the certificate chain and redirect. Try an invalid hostname and direct external access. Both must fail. |
| B03 · Identity | Identity administrators register the callback and assign individual MFA identities to the four role groups. | Test sign-in, missing MFA, wrong issuer, missing group, revocation and session expiry. Verify separation of duties. |
| B04 · ERP | Procurement publishes a read-only order export with evidence references and monotonic revisions. | Preview a valid batch, repeat it and test one invalid row. Confirm no partial update and compare the latest revision to the ERP. |
| B05 · Data and keys | Operations and privacy owners restrict access to keys, volumes, logs, originals and retention settings. | Test denied access with a separate user. Check logs for sensitive fields and verify access to a protected recovery copy. |
| B06 · Recovery | Operations stores an encrypted backup, its signed checkpoint and independently protected keys. | Rehearse an isolated restore and verify file integrity and event chains. Record duration, recovery point and discrepancies. |
| B07 · Updates and outages | Operations pauses imports and external jobs, records current work and approves a maintenance window. | Restore service, check sign-in and a sample document, then compare journal activity before resuming. Follow the operations guide on failure. |
| B08 · Optional connections | IT and the business owner approve test endpoints, credentials, data transfers and trust anchors. | Follow the connections guide. Test successful and failed requests, stale data and revoked permissions. Disable a failing integration. |
| B09 · External enforcement | ERP owners inventory every payment channel including exports, manual files and emergency paths. | Test bypasses and parallel retries in isolation. Keep observation mode until separate controls cover every channel. |
| B10 · Rule or key changes | Operations records the approved change, version, impact and rollback procedure. | Run regression cases, re-evaluate open items and prove that obsolete evidence cannot be reused. |

For a failed check, record the owner, impact, reference and next review date. Recheck after remediation. New external tasks need a named owner, an independent source, a negative test and a recovery path.
