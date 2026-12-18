# Operations guide

Use test data only. The ERP remains available throughout observation mode.

## Local startup

Install Docker with Compose v2, OpenSSL and a POSIX shell. Run `./start.sh` in the project root and open its printed address. The first build fetches pinned KoSIT and Mustang artifacts. The parser runs without networking. Run `./ops/oic status` to verify services and `./ops/oic stop` to stop. Use `OIC_PORT=8847 ./start.sh` if needed. Keep the demo bound to loopback. Restarting retains the database and runs migrations.

## Walk through the demo

1. As **Accounts Payable**, open RE-1042. The simulated bank match leaves the first account unresolved. Expand **Review instructions** and **Callback exercise**.
2. Choose **Record callback**. Enter `DE89370400440532013000`, North Mill Paper KG, 3280.00 EUR, RE-1042, contact role Accounts Payable and reference EK-51. On an upgraded demo, use the original supplier shown in the exercise. Existing installations retain their original buyer and suppliers, so new sample imports may flag differing identities. These values are for simulation only. In an independent review use the answers given by the contact.
3. Switch to **Reviewer**. Compare the bank display, full account and current draft independently. Enter the payment ID displayed in the case, RE-1042 as the reference and a fictitious test portal reference.
4. Switch back to **Accounts Payable** and reconcile a journal entry. Only a matching booked entry with a unique journal reference closes the case. Check the Closed filter.
5. For a negative test before closure, change the draft IBAN to `DE12500105170648489890`. The conflict blocks the draft. Earlier checks remain visible in history and cannot cover the new draft.

Older sample evidence may have expired. Record a fresh simulated bank result. Pilot assumptions are 24 hours for a manual bank observation and seven days for a callback. Review those limits with the process owner.

## Import orders and invoices

Procurement uploads a UTF-8 semicolon-separated [order file](../examples/orders.csv) in Inbox. Review the preview before applying it.

| Column | Meaning |
| --- | --- |
| order, supplier, amount | Order ID, legal name and expected amount in EUR |
| received | `yes` for confirmed delivery, otherwise `no` |
| status | `first`, `contract`, `paid` with approved payment history or `revoked` |
| account, proof | Leave the account empty for first use. Otherwise supply the full IBAN and independent evidence reference. |
| contact | Internal reference to a previously confirmed contact |
| itp, revision | `yes` if ITP is required, otherwise `no`. Increase the positive revision on every material change. |

As Accounts Payable upload [the UBL example](../examples/xrechnung.xml) for order 8053 and refresh Inbox. [The incomplete example](../examples/invoice.xml) should fail formal validation. Identical inputs are recognized. To test folder intake, copy a temporary file and rename it only when complete.

```sh
docker cp examples/xrechnung.xml oic-demo-worker-1:/inbox/test.tmp
docker exec oic-demo-worker-1 mv /inbox/test.tmp /inbox/test.xml
```

The worker removes its working copy after encrypted storage. Retain the independent original. The structured path requires one supported document, order, due date, EUR and a single account. EML requires one supported attachment. Visual PDF entry is manual. There is no OCR. KoSIT validates XML and Mustang checks supported hybrid PDFs. Always compare the visible payee, amount and IBAN. Report discrepancies and follow F06 on parser errors. Retry after technical correction. Submit corrected documents as new files. Different content for the same invoice identity requires investigation.

## Journal

Use the current case ID and version. Import a semicolon-separated UTF-8 file with the exact header below.

```text
case_id;version;payment_id;reference;payee;iban;amount;currency;source;status
```

Payment details must match the reviewed draft. Use a unique journal reference as source and `pending`, `booked`, `rejected` or `cancelled` as status. Review the preview and confirm. Invalid batches are rejected together. On conflict reload the case and verify the external journal before attempting another action.

## Isolated pilot

```sh
export OIC_MODE=pilot
./ops/oic prepare
docker build -t oic-local:dev .
docker build -f Dockerfile.parser -t oic-parser:dev .
```

1. Set the exact buyer, internal hostname without scheme, HTTPS issuer and client ID in `private/pilot.env`. Store the client secret in `private/pilot/oidc`. Restrict host access. Grant container UID 10001 read access to required mounts, using targeted ACLs on Linux where necessary.
2. Register `https://<internal-host>/oidc/callback/`. Require a stable subject, issuer, MFA in `amr` and approved groups `OIC-Procurement`, `OIC-Accounts Payable`, `OIC-Reviewer` and `OIC-Operations`. Test loss of role and session expiry.
3. Configure internal TLS in front of loopback port 8846. Preserve Host, overwrite X-Forwarded-Proto with https, limit uploads and prevent logging OIDC codes. Evaluate deployment warnings. HSTS applies to this host without subdomain inclusion or preload.
4. Run `./ops/oic check` and `./ops/oic up`. Verify [B01–B10](planning/External-checks.md) and any [optional connections](Connections.md). Retain reviewed image IDs and dependencies. Distribution images are built locally.
5. Use `unset OIC_MODE` before operating the demo. Keep projects, credentials and volumes separate.

## Upgrade from the single-language release

Back up first. Stop the previous services. For pilot installations update identity-provider groups to the exact strings above and update API clients to the [current routes and values](openapi.json). The database migration updates role names, routes, import states and control results. Original identities and signed history remain intact.

The startup helpers move an existing generated hexadecimal password from the private environment file to `private/demo-db/password` or `private/pilot-db/password`. The parent directory is owner-only. Compose mounts the file read-only for both services. Keep that directory private. If values conflict, recover the credential for the existing database before restarting. For a custom password, copy the exact value into the protected file and remove the old variable after verification. Never replace a live database credential by deleting the file.

## Backup and recovery

Pause intake and polling, drain jobs and prevent changes. Use Bash, GnuPG and a strong passphrase held in a separate protected file.

```sh
export OIC_PASSPHRASE_FILE=/protected/path/backup-passphrase
./ops/oic audit
archive=$(./ops/oic backup)
./ops/oic rehearse "$archive"
```

- Preserve the signed JSON checkpoint and public verification key in independent write-protected storage. An administrator with full local access can change local records.
- The encrypted PostgreSQL archive includes encrypted originals. Store application keys, configuration, release and pending intake independently. Demo keys live in the `oic-demo_state` volume. Losing the keys prevents recovery.
- Rehearsal restores into an isolated temporary database limited to 1 GiB. Keep the matching JSON and archive together. The check verifies signature, event chain tips and original count. Compare the journal independently and record duration and results under B06.
- Rehearse before updates. Save previous image IDs, stop services and start reviewed images. Test migration, sign-in, a sample document and journal. On failure keep intake paused. Roll back images only for compatible schemas. Otherwise restore into a separate environment with the matching keys, reconcile intervening events and obtain operational approval before switching over.

## API

The [local API](openapi.json) uses the current session. POST requires a CSRF token and Idempotency-Key. Use a fresh key for changed input. Reload the case on HTTP 409. A replay describes the original operation. Always read current state before acting. Reservations are simulations and cannot stop payments in the ERP.
