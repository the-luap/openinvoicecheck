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
    must(len(content) <= 2_000_000, "CSV zu groß.")
    rows = {}
    try:
        table = csv.DictReader(
            io.StringIO(content.decode("utf-8-sig")), delimiter=";", strict=True
        )
        must(
            table.fieldnames == FIELDS.split(";"),
            "Spalten stimmen nicht mit der CSV-Vorlage überein.",
        )
        for line, row in enumerate(table, 2):
            try:
                must(
                    None not in row and None not in row.values(),
                    "Spalten fehlen oder sind überzählig.",
                )
                key = field(row, "order", 80)
                must(key not in rows, "Doppelte Bestellung.")
                clean = {k: field(row, k, 180) if row[k] else "" for k in row}
                clean["supplier"] = field(row, "supplier", 180)
                clean["amount"] = money(row["amount"])
                must(
                    clean["received"] in ("yes", "no")
                    and clean["itp"] in ("yes", "no"),
                    "yes oder no erwartet.",
                )
                status = clean["status"]
                must(
                    status in ("first", "contract", "paid", "revoked"),
                    "Unbekannter Kontostatus.",
                )
                if status != "first":
                    clean["account"] = iban(row["account"])
                    field(row, "proof", 180)
                else:
                    must(
                        not row["account"],
                        "Erstkonto darf keine Bestands-IBAN enthalten.",
                    )
                must(
                    row["revision"].isascii()
                    and row["revision"].isdigit()
                    and 0 < int(row["revision"]) < 2**31,
                    "Revision ungültig.",
                )
                rows[key] = clean
            except Invalid as exc:
                raise Invalid(f"Zeile {line} · {exc}")
    except (UnicodeError, csv.Error):
        raise Invalid("UTF-8 und Semikolon als Trennzeichen erforderlich.")
    must(0 < len(rows) <= 10000, "1 bis 10.000 Zeilen pro Datei.")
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
                "Geänderte Bestellungen benötigen eine höhere ERP-Revision.",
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
            record(case, d, actor, "ERP-Änderung · Nachweise entwertet")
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

    require(user, "Buchhaltung")
    must(len(content) <= 2_000_000, "Journal zu groß.")
    system()
    rows = {}
    refs = set()
    try:
        table = csv.DictReader(
            io.StringIO(content.decode("utf-8-sig")), delimiter=";", strict=True
        )
        must(
            table.fieldnames == JOURNAL.split(";"),
            "Spalten stimmen nicht mit der Journalvorlage überein.",
        )
        for line, row in enumerate(table, 2):
            try:
                must(
                    None not in row and None not in row.values(),
                    "Spalten fehlen oder sind überzählig.",
                )
                pk = UUID(row.pop("case_id"))
                version = row.pop("version")
                ref = field(row, "source")
                must(pk not in rows and ref not in refs, "Doppelter Journaleintrag.")
                case = Case.objects.select_for_update().get(pk=pk)
                data = case.data()
                must(
                    str(case.version) == version and not case.closed,
                    "Akte abgeschlossen oder nicht aktuell.",
                )
                must(
                    data.get("review", {}).get("scope") == case.scope,
                    "Gegenprüfung fehlt.",
                )
                must(
                    row["status"] in ("pending", "booked", "rejected", "cancelled"),
                    "Journalstatus unbekannt.",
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
                    "Abweichung zum Zahlungsentwurf.",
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
                    str(exc) if isinstance(exc, Invalid) else "Ungültige Akten-ID."
                )
                raise Invalid(f"Zeile {line} · {message}")
    except (UnicodeError, csv.Error):
        raise Invalid("UTF-8 und Semikolon als Trennzeichen erforderlich.")
    must(0 < len(rows) <= 1000, "1 bis 1.000 Journalzeilen pro Datei.")
    return rows
