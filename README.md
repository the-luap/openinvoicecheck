<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/SVG/OpenInvoCheck-Horizontal-Inverse.svg">
  <img alt="OpenInvoCheck" src="assets/brand/SVG/OpenInvoCheck-Horizontal.svg" width="360">
</picture>

OpenInvoCheck is a self-hosted invoice review tool for accounts payable teams. It compares an invoice with the purchase order, the supplier’s payment history and the bank’s response.

A supplier’s first invoice is a good example. The bank may confirm that the name matches the IBAN, but the buyer has never paid that account. OpenInvoCheck flags the gap and shows the reviewer which contact to call. If someone edits the payment draft later, the old confirmation stays in the history and the new draft needs its own checks.

**Pilot status.** Use synthetic data only. OpenInvoCheck records the review. Payments can still go through your ERP or bank portal, even when a case is blocked here.

![Invoice queue showing a payee mismatch, a first account and a change of account](docs/screenshots/cases.png)

## Run the demo

You need Git, Docker with Compose v2, OpenSSL and a POSIX shell. The first build downloads the document validators and Python dependencies.

```sh
git clone https://github.com/the-luap/openinvoicecheck.git
cd openinvoicecheck
./start.sh
```

Open the address printed in the terminal. The demo starts with three sample invoices and needs no external accounts. Keep it local because anyone who can reach it can switch roles. The language switch lets you choose English or German.

Use `./ops/oic stop` to stop the demo. Running `./start.sh` again keeps your data. If the port is busy, use `OIC_PORT=8847 ./start.sh`.

### Try invoice RE-1042

1. Choose **Accounts Payable** and open **RE-1042**. Compare the account on the invoice with the empty account field on the order.
2. Expand **Callback exercise** for the test answers. Select **Record callback**, enter the answers and use `EK-51` as the contact reference. Select **Compare details**.
3. Switch to **Reviewer** and reopen the invoice. Check the draft against the simulated bank result. The [demo walkthrough](docs/Operations.md#walk-through-the-demo) also shows how to test a conflicting IBAN.

![Invoice RE-1042 beside order 8051, with the bank response and case history](docs/screenshots/review.png)

<details>
<summary>Callback form and instructions</summary>

![The reviewer enters the supplier’s answers without seeing the expected IBAN](docs/screenshots/callback.png)

</details>

## How a case moves through review

```mermaid
flowchart TD
    A["Invoice"] --> B["Save the original and parse it offline"]
    B --> C{"Compare the payment draft"}
    D["Order and account history"] --> C
    E["Bank result and supplier confirmation"] --> C
    C -->|Conflict| F["Block the case"]
    C -->|Missing evidence| G["Ask for a check"]
    G -->|Evidence recorded| C
    C -->|Checks pass| H["Review the final draft"]
    H --> I["Match the external journal entry"]
    I -->|Booked| J["Close the case"]
```

First and changed accounts require a second reviewer. A bank mismatch blocks the case even after a successful callback. Only a matching booked entry in the payment journal closes it.

The pilot covers one buyer, one direct supplier payee and a single EUR account per invoice. It accepts supported UBL, CII and hybrid PDF invoices, email attachments and a [limited ITP profile](docs/Connections.md). Image-only PDFs require manual entry.

## Guides

- [Operations](docs/Operations.md) covers installation, upgrades, backups and recovery.
- [External checks](docs/planning/External-checks.md) explains what to verify outside the app. The same instructions are available under **Help**.
- [Connections](docs/Connections.md) covers mail, ERP imports, payee checks and ITP verification.
- [Technical design](docs/ITP-design.md) and [OpenAPI](docs/openapi.json) describe the review rules and API.
- [Development](docs/Development.md) explains how to run tests, update translations and capture screenshots. [CI results](https://github.com/the-luap/openinvoicecheck/actions/workflows/checks.yml) are public.
- [Pilot plan](docs/Implementation.md) and [usability tests](docs/planning/UX.md) cover rollout and evaluation.

## Project notes

OpenInvoCheck was built with AI assistance, including the code, interface, tests, documentation and initial logo concepts.

No project license has been granted.
