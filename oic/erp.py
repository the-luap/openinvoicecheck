"""One atomic, buyer-specific CSV batch. Empty fields never imply confidence."""

import csv
import io

from django.db import transaction
from django.utils import timezone

from .domain import Invalid, field, iban, money, must, sha
from .models import Case, Purchase, read, seal
from .services import bump, record, system

FIELDS = "order;supplier;amount;received;status;account;proof;contact;itp;revision"


def preview(content):
    must(len(content) <= 2_000_000, "CSV too large.")
    rows = {}
    try:
        table = csv.DictReader(
            io.StringIO(content.decode("utf-8-sig")), delimiter=";", strict=True
        )
        must(
            table.fieldnames == FIELDS.split(";"),
            "Columns do not match the CSV template.",
        )
        for line, row in enumerate(table, 2):
            try:
                must(
                    None not in row and None not in row.values(),
                    "Missing or extra columns.",
                )
                key = field(row, "order", 80)
                must(key not in rows, "Duplicate order.")
                clean = {k: field(row, k, 180) if row[k] else "" for k in row}
                clean["supplier"] = field(row, "supplier", 180)
                clean["amount"] = money(row["amount"])
                must(
                    clean["received"] in ("yes", "no")
                    and clean["itp"] in ("yes", "no"),
                    "Expected yes or no.",
                )
                status = clean["status"]
                must(
                    status in ("first", "contract", "paid", "revoked"),
                    "Unknown account status.",
                )
                if status != "first":
                    clean["account"] = iban(row["account"])
                    field(row, "proof", 180)
                else:
                    must(
                        not row["account"],
                        "A first account cannot include an existing IBAN.",
                    )
                must(
                    row["revision"].isascii()
                    and row["revision"].isdigit()
                    and 0 < int(row["revision"]) < 2**31,
                    "Invalid revision.",
                )
                rows[key] = clean
            except Invalid as exc:
                raise Invalid(f"Row {line} · {exc}")
    except (UnicodeError, csv.Error):
        raise Invalid("Use UTF-8 and semicolon separators.")
    must(0 < len(rows) <= 10000, "Use 1 to 10,000 rows per file.")
    return rows


@transaction.atomic
def apply_csv(content, actor):
    state = system()
    rows = preview(content)
    count = 0
    for key, row in sorted(rows.items()):
        current = Purchase.objects.filter(pk=key).first()
        revision = int(row["revision"])
        if current:
            if read(current.payload) == row:
                continue
            must(
                revision > current.revision,
                "Changed orders require a higher ERP revision.",
            )
        Purchase.objects.update_or_create(
            number=key, defaults=dict(payload=seal(row), revision=revision)
        )
        count += 1
        for case in (
            Case.objects.select_for_update()
            .filter(order=key, closed=False)
            .order_by("pk")
        ):
            d = case.data()
            bump(case, d)
            record(case, d, actor, "ERP update · Evidence invalidated")
    state.last_csv = timezone.now()
    state.owner = actor
    state.csv_digest = sha(content)
    state.save()
    return count


JOURNAL = (
    "case_id;version;payment_id;reference;payee;iban;amount;currency;source;status"
)


@transaction.atomic
def journal(content, user, *, apply=False):
    """Match the immutable draft. Validate the entire batch before committing."""
    from uuid import UUID
    from .services import change, verify_fields
    from .access import require

    require(user, "Accounts Payable")
    must(len(content) <= 2_000_000, "Journal too large.")
    system()
    rows = {}
    refs = set()
    try:
        table = csv.DictReader(
            io.StringIO(content.decode("utf-8-sig")), delimiter=";", strict=True
        )
        must(
            table.fieldnames == JOURNAL.split(";"),
            "Columns do not match the journal template.",
        )
        for line, row in enumerate(table, 2):
            try:
                must(
                    None not in row and None not in row.values(),
                    "Missing or extra columns.",
                )
                pk = UUID(row.pop("case_id"))
                version = row.pop("version")
                ref = field(row, "source")
                must(pk not in rows and ref not in refs, "Duplicate journal entry.")
                case = Case.objects.select_for_update().get(pk=pk)
                data = case.data()
                must(
                    str(case.version) == version and not case.closed,
                    "Case closed or out of date.",
                )
                must(
                    data.get("review", {}).get("scope") == case.scope,
                    "Second review required.",
                )
                must(
                    row["status"] in ("pending", "booked", "rejected", "cancelled"),
                    "Unknown journal status.",
                )
                must(
                    verify_fields(
                        row,
                        data,
                        [
                            "payment_id",
                            "reference",
                            "payee",
                            "iban",
                            "amount",
                            "currency",
                        ],
                    ),
                    "Payment draft mismatch.",
                )
                if apply:
                    change(user, pk, version, "reconcile", row)
                refs.add(ref)
                rows[pk] = dict(
                    case=case.number,
                    payee=row["payee"],
                    reference=ref,
                    status=row["status"],
                    amount=row["amount"],
                )
            except (ValueError, Case.DoesNotExist) as exc:
                message = (
                    str(exc) if isinstance(exc, Invalid) else "Invalid case ID."
                )
                raise Invalid(f"Row {line} · {message}")
    except (UnicodeError, csv.Error):
        raise Invalid("Use UTF-8 and semicolon separators.")
    must(0 < len(rows) <= 1000, "Use 1 to 1,000 journal rows per file.")
    return rows
