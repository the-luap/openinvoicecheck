# Set up connections

The demo uses synthetic data. Optional pilot connections start disabled. Assign an owner and authorize each test system before activation. OIDC is required for the pilot.

## B08 · Configure a pilot

1. Follow [Operations](Operations.md) and run `OIC_MODE=pilot ./ops/oic prepare`. Limit access to the private directory and service account.
2. Add only approved sections to `private/pilot/connections.json`. An empty object `{}` disables optional connections. Replace placeholders privately.
3. Run `OIC_MODE=pilot ./ops/oic check` to validate the configuration. Test network permissions separately. Restrict outgoing connections before starting the services. Polling begins immediately.
4. Stop and start the pilot with `OIC_MODE=pilot ./ops/oic stop` and `OIC_MODE=pilot ./ops/oic up` after changes. Reopen affected cases after changes to trust anchors. Inspect timestamps in Operations and record a B08 ticket reference without personal data or keys.
5. On failure, pause intake and compare the last local revision with the ERP. A configured ERP sync that failed or is over ten minutes old prevents bank requests, second review, reservations and booking completion in OIC. Remove the section, restart and revoke access to disconnect.

```json
{
  "mail": {"host":"imap.example.invalid","user":"test","password":"<mail-secret>"},
  "erp": {"url":"https://erp.example.invalid/oic/orders.csv","token":"<read-token>"},
  "bank": {"key":"<test-key>"}
}
```

## Mail

Use a dedicated read-only IMAP inbox over TLS on port 993. The service reads up to 20 messages per minute with BODY.PEEK. It starts at the oldest UID initially and after a UIDVALIDITY change. Allow one supported attachment per message.

**Verify** that an unread test message with one XML attachment stays unread and creates one case across restarts. Two attachments must fail. A message over 10 MB stops polling at that UID. Securely move it out of the source folder and resubmit the invoice through a supported channel. Revoke read access and check the alert.

## B04 · ERP

Publish a read-only HTTPS [order export](../examples/orders.csv) of at most 2 MB. Use a dedicated bearer token. URLs cannot contain credentials or query parameters. Redirects are rejected. Valid batches are applied about every five minutes. For interactive previews use Inbox. Reconcile journals separately.

**Verify** that an identical batch leaves revisions unchanged, a new IBAN at a higher revision invalidates evidence and a bad last row rejects the entire batch. Test an expired token and compare the last successful import with the ERP.

## F05 · Payee checks

Obtain explicit approval for costs and disclosure before configuring the [BAV v4 service](https://developer.iban.com/bav-api). Accounts Payable compares the expected ERP name and full draft IBAN and explicitly requests a check. Those fields and the API key go to the provider. Worker health only describes queue processing.

**Verify** match, partial match, mismatch and outage using approved test values. Missing or unrelated responses remain open. A mismatch blocks the case. Old results must disappear on a new draft. Check uncertain requests with the provider before retrying. Interrupted requests already started are not automatically resent. The reviewer must check the bank display independently.

## ITP · Local exchange profile

The restricted [ITP Core -00](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-11) profile accepts directly issued invoices with embedded XML or PDF. Document URLs are never fetched. Arrange a controlled verifier and independently checked participant mappings. Replace each public Ed25519 key with 64 lowercase hexadecimal characters.

```json
{
  "itp": {
    "verifier": "https://node.example.invalid/itp",
    "key": "<verifier-public-key>",
    "buyer": "BUYER-PID",
    "sellers": {
      "SELLER-PID": {"name":"Example Works GmbH","key":"<seller-public-key>"}
    }
  }
}
```

- A `.itp` or `.json` file carries an envelope directly or an object containing `envelope` and `verification`. The signed envelope uses a JCS payload, issuer signature, JWK thumbprint as kid and itp_evidence. OIC retains the encrypted original.
- The verifier supplies a compact `itp-verification+jws` report using Ed25519 and kid. All eight steps must appear exactly once and pass. The verifier is responsible for participant documents, revocation, transparency, status chains and external evidence.
- Local extensions require `oic_bundle_digest` over the complete JCS envelope using SHA-256 and `oic_key_bound_at` for the independently established binding time. Use UTC with Z. Keys need 72 hours of history at verification. Reports expire after 24 hours. Import a fresh report against the same document after expiry.
- Run `python manage.py test oic.quality.test_itp`. Test a signed report and an altered amount. Reject invalid signatures and contradictory amounts. Missing reports remain unresolved. Reimport as XML must preserve adverse evidence.
- Delegation, remote documents and private account attestations cannot establish a positive result in this profile. A new account requires separate confirmation.

## Hybrid invoices

The offline parser checks one embedded CII factur-x.xml with [Mustang 2.27.0](https://github.com/ZUGFeRD/mustangproject/releases/tag/core-2.27.0). PDF/A-3, metadata, EN 16931 XML and overall validation must pass. Bundled ZF 2.6 rules do not establish coverage of every older profile. Missing order, due date or unambiguous account prevents structured import. Compare the visible PDF separately and report discrepancies.

## Pilot report

Sample each account category weekly, including standard cases. Reviewers record an assessment and reference against one version. A missed critical discrepancy requires pausing the pilot, checking affected invoices independently and documenting the incident. Assessments leave the route unchanged.
