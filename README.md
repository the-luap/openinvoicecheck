<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/SVG/OpenInvoCheck-Horizontal-Inverse.svg">
    <img alt="OpenInvoCheck" src="assets/brand/SVG/OpenInvoCheck-Horizontal.svg" width="460">
  </picture>
</p>

<p align="center"><strong>Check an invoice against the order, the supplier and the account before anyone pays.</strong></p>

<p align="center">
  <a href="https://github.com/the-luap/openinvoicecheck/actions/workflows/checks.yml"><img alt="CI checks" src="https://github.com/the-luap/openinvoicecheck/actions/workflows/checks.yml/badge.svg?branch=main"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#walk-through-a-case">Walkthrough</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="#development">Development</a>
</p>

## Why OpenInvoCheck?

A familiar supplier sends an invoice with a new IBAN. The XML is valid, the amount matches the order and the bank recognizes the account holder. **Did the supplier ask to use that account for this order?** Answering that question takes evidence from outside the invoice.

OpenInvoCheck (OIC) is a self-hosted application for Procurement and Accounts Payable. It brings the original invoice, purchase order, approved account history and bank response into one case. Each finding explains what is missing, who can check it and how to record the result. Reviewers can see which payment draft each check covered.

> [!IMPORTANT]
> This is an **observation-mode pilot** for synthetic data. OIC records findings and review decisions. It cannot authorize payments or prevent someone from paying through an ERP or bank portal.

![Open cases sorted by urgency, with a bank mismatch, an unconfirmed first account and a changed account awaiting second review](docs/screenshots/cases.png)

## Quick start

Use Docker with Compose v2, a POSIX shell, OpenSSL and Git. The first build downloads the application dependencies and pinned document validators.

```sh
git clone https://github.com/the-luap/openinvoicecheck.git
cd openinvoicecheck
./start.sh
```

Open the address printed by the startup script and choose **Accounts Payable**. The demo creates three sample cases on first launch. It needs no bank, mailbox or ERP credentials. Anyone with access can switch roles, so keep it on the local machine.

- Use the language button in the header to switch between English and German. The first visit follows the browser language, with English as the fallback.
- If the port is busy, run `OIC_PORT=8847 ./start.sh`.
- Run `./ops/oic status` to inspect services and `./ops/oic stop` to stop them. Run `./start.sh` again to resume with the same data.

## How it works

```mermaid
flowchart TD
    A["Invoice upload, folder or mailbox"] --> B["Store the original and parse offline"]
    B --> C["Compare invoice, order and payment draft"]
    D["ERP order, receipt and account history"] --> C
    E["Bank response and independent evidence"] --> C
    C --> F{"What does the evidence show?"}
    F -->|Conflict| G["Block the case and investigate"]
    F -->|Missing or expired| H["Request a specific check"]
    H -->|Record evidence| C
    F -->|First or changed account confirmed| I["Second review"]
    F -->|Known approved account| J["Standard process"]
    I --> K["Compare the final draft"]
    J --> K
    K --> L["Reconcile the external journal"]
    L -->|Matching booked entry| M["Close the case"]
```

The parser handles supported UBL and CII invoices, hybrid PDFs, email attachments and a restricted ITP profile. Visual PDFs require manual entry. A formal validation result describes the file. The order and independent account evidence establish what the buyer expected.

A changed draft invalidates earlier evidence. The history keeps the previous versions so a reviewer can trace which details changed. An unresolved bank mismatch remains blocking even after a successful callback.

## Walk through a case

1. Open **RE-1042** and expand **Why this result?**. The order and account holder match, but the account has no independent confirmation.
2. Open **Callback exercise** for the synthetic answers. Choose **Record callback** and enter the details for contact `EK-51`. The application compares the full account number and invoice details.
3. Choose **Switch role** and sign in as **Reviewer**. Reopen the case and compare the latest draft against the simulated bank result. The [walkthrough](docs/Operations.md#walk-through-the-demo) includes a negative test.

![Case RE-1042 with the missing account confirmation, supporting evidence, available tasks and version history](docs/screenshots/review.png)

<details>
<summary>See the callback form and its built-in instructions</summary>

![Callback form with independent contact reference, blank account fields and step-by-step guidance](docs/screenshots/callback.png)

</details>

## Documentation

The **Help** page includes searchable instructions in both languages. Search for `F04` to find the callback procedure or `B06` for recovery checks.

| Goal | Guide |
| --- | --- |
| Run a demo, upgrade or rehearse recovery | [Operations](docs/Operations.md) |
| Check a supplier, bank result or journal entry | [External checks](docs/planning/External-checks.md) |
| Connect a test mailbox, ERP export, payee service or ITP verifier | [Connections](docs/Connections.md) |
| Understand decisions and integration boundaries | [Technical design](docs/ITP-design.md) · [OpenAPI](docs/openapi.json) |
| Evaluate the pilot | [Implementation plan](docs/Implementation.md) · [UX requirements](docs/planning/UX.md) |
| Reproduce the decision tests | [Technical review](docs/review/README.md) · [PDF](docs/review/Technical-review.pdf) |

For offline use, open `docs/index.html` or `demo/invoice-checks.html` in a browser after cloning. The standalone simulation covers eight synthetic scenarios.

## Development

Use Python 3.13 and [uv](https://docs.astral.sh/uv/). Node.js and Chromium are needed for the browser checks.

```sh
uv venv --python 3.13
uv pip install -r requirements-qa.txt
.venv/bin/coverage run manage.py test oic.acceptance oic.quality tests --noinput
.venv/bin/coverage report
npm install --prefix data/qa --ignore-scripts axe-core@4.14.1
.venv/bin/python -m playwright install chromium
.venv/bin/python manage.py test checks.browser --noinput
```

The local default is SQLite. [CI](.github/workflows/checks.yml) uses PostgreSQL for concurrent reservations, enforces 95.01% line coverage on the configured application code and exercises the browser, policy matrix, document validators and API schema. Set `OIC_SCREENSHOTS=1` on the browser test command to refresh the screenshots from the isolated test database.

Keep source, comments and documentation in English. German interface strings and help live in [the German locale](oic/locale/de/). After changing the catalog, rebuild it with GNU gettext and run the language tests.

```sh
msgfmt --check-format -o oic/locale/de/LC_MESSAGES/django.mo oic/locale/de/LC_MESSAGES/django.po
.venv/bin/python manage.py test oic.quality.test_languages
```

## Scope and license

The pilot targets one buyer per installation, EUR, a direct supplier payee and a single payment account. Live provider acceptance, full independent ITP verification and enforced payment controls remain outside this release. Keep real invoices, credentials and keys out of Git.

No project license has been granted. The original reference archive is preserved at the `referenz-0.1` tag.
