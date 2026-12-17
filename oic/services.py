from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .access import require
from .domain import (
    RULE,
    Conflict,
    Invalid,
    decision,
    draft,
    field,
    iban,
    invoice,
    money,
    must,
    scope,
    tag,
)
from .models import (
    BankJob,
    Booking,
    Case,
    ConnectionState,
    Envelope,
    Event,
    Purchase,
    Reservation,
    System,
    read,
    seal,
)
from .policy import Bank, Route

ROLES = {
    "callback": ("Buchhaltung",),
    "bank": ("Buchhaltung",),
    "payment": ("Buchhaltung",),
    "sight": ("Buchhaltung",),
    "channel": ("Einkauf",),
    "review": ("Zweitprüfung",),
    "reconcile": ("Buchhaltung",),
    "report": ("Einkauf", "Buchhaltung", "Zweitprüfung"),
    "assign": ("Einkauf", "Buchhaltung", "Zweitprüfung"),
}
FIELDS = {
    "callback": {"iban", "amount", "number", "payee", "position", "source"},
    "bank": {"result", "source", "iban", "payee"},
    "payment": {
        "iban",
        "amount",
        "currency",
        "reference",
        "due",
        "payee",
        "payment_id",
    },
    "sight": {"source", "result", "iban", "amount", "payee"},
    "channel": {"source", "result"},
    "review": {
        "result",
        "source",
        "iban",
        "payee",
        "amount",
        "reference",
        "payment_id",
    },
    "reconcile": {
        "source",
        "iban",
        "amount",
        "payment_id",
        "reference",
        "payee",
        "currency",
        "status",
    },
    "report": {"source"},
    "assign": {"reminder"},
}


def system():
    sys = System.objects.select_for_update().get(pk=1)
    must(
        sys.profile == settings.PROFILE and sys.buyer == settings.BUYER,
        "Installation und Profil passen nicht zusammen.",
    )
    return sys


def erp_current():
    if "erp" not in settings.CONNECTIONS:
        return True
    now = timezone.now()
    return ConnectionState.objects.filter(
        pk="erp",
        healthy=True,
        updated__gte=now - timedelta(minutes=10),
        updated__lte=now,
    ).exists()


def require_erp():
    if not erp_current():
        raise Conflict("ERP-Abruf fehlt oder ist veraltet. B04 prüfen.")


def chain(previous, event):
    return tag(
        settings.SECRET_KEY,
        previous,
        str(event.case_id),
        event.version,
        event.actor,
        event.action,
        event.created.isoformat(),
        event.snapshot,
    )


def record(case, data, actor, action):
    now = timezone.now()
    verdict = decision(data, now.timestamp())
    if (
        case.closed
        or not data.get("review")
        or verdict.route not in (Route.FIRST, Route.NORMAL)
        or data.get("journal", {}).get("status") in ("cancelled", "rejected")
    ):
        Reservation.objects.filter(case=case, active=True).update(active=False)
        data.pop("reservation", None)
    case.route = verdict.route.value
    case.reasons = list(verdict.reasons)
    case.payload = seal(data)
    case.version += 1
    expiry = [
        v["until"]
        for k in ("bank", "callback", "review", "itp")
        if (v := data.get(k))
        and isinstance(v, dict)
        and "until" in v
        and v["until"] > now.timestamp()
    ]
    case.expires = (
        datetime.fromtimestamp(min(expiry), tz=now.tzinfo)
        if expiry and not case.closed
        else None
    )
    case.save()
    event = Event(
        case=case,
        actor=actor,
        action=action,
        version=case.version,
        created=now,
        snapshot=seal(
            dict(
                data=data,
                route=case.route,
                reasons=case.reasons,
                scope=case.scope,
                draft=case.draft,
                closed=case.closed,
                owner=case.owner,
                rule=RULE,
            )
        ),
    )
    previous = case.events.first()
    event.digest = chain(previous.digest if previous else "", event)
    event.save()
    return case


def bind(case, data):
    if data.get("bank", {}).get("result") == "no_match":
        data["contradiction"] = data["bank"]
    if record := Purchase.objects.filter(pk=case.order).first():
        data.update(erp=read(record.payload), revision=record.revision)
    if data.pop("bank_job", None):
        BankJob.objects.filter(case=case).delete()
    for k in ("callback", "bank", "review", "channel", "journal"):
        data.pop(k, None)
    case.scope = scope(settings.SECRET_KEY, data, case.digest, case.draft)


def verify_scope(case, data):
    """Resolve stale evidence before using a stored route on a write path."""
    for key in ("callback", "bank", "channel", "review"):
        if key in data and data[key].get("scope") != case.scope:
            raise Conflict(
                "Nachweise passen nicht zur Entwurfsversion. Akte prüfen lassen."
            )


def bump(case, d):
    case.draft += 1
    bind(case, d)


@transaction.atomic
def register(
    raw,
    digest,
    actor,
    *,
    itp=False,
    contradiction=False,
    kind="XML",
    formal="unavailable",
):
    system()
    inv = invoice(raw)
    if isinstance(itp, dict) and itp.get("core"):
        entry, created = Envelope.objects.get_or_create(
            identifier=itp["id"], defaults={"core": itp["core"], "document": digest}
        )
        if not created and (entry.core != itp["core"] or entry.document != digest):
            previous = Case.objects.select_for_update().get(digest=entry.document)
            if not previous.closed:
                old = previous.data()
                old["itp"] = {"status": "invalid"}
                bump(previous, old)
                record(previous, old, "System", "ITP-ID mit abweichendem Inhalt")
            itp = {"status": "invalid"}
    if existing := Case.objects.select_for_update().filter(digest=digest).first():
        if itp and not existing.closed:
            data = existing.data()
            old = data.get("itp") or {}
            if old != itp and (
                not isinstance(old, dict) or old.get("status") != "invalid"
            ):
                data["itp"] = itp
                bump(existing, data)
                record(existing, data, actor, "ITP-Nachweis aktualisiert")
        return existing
    identity = tag(
        settings.SECRET_KEY,
        inv["buyer"],
        inv["supplier"].casefold(),
        inv["number"].casefold(),
    )
    related = list(Case.objects.select_for_update().filter(identity=identity))
    for other in related:
        if not other.closed:
            old = other.data()
            old["duplicate"] = True
            old.pop("review", None)
            record(other, old, "System", "Weitere Version derselben Rechnung")
    case = Case(
        digest=digest,
        identity=identity,
        number=inv["number"],
        supplier=inv["supplier"],
        order=inv["order"],
        due=inv["due"],
    )
    data = dict(
        invoice=inv,
        payment=draft(
            dict(inv, reference=inv["number"], payment_id="OIC-" + str(case.id))
        ),
        buyer_conflict=inv["buyer"] != settings.BUYER,
        duplicate=bool(related),
        kind=kind,
        formal=formal,
        itp=itp,
        contradiction=contradiction,
    )
    bind(case, data)
    return record(case, data, actor, "Beleg eingegangen")


def refresh_locked(case):
    if case.closed:
        return
    data = case.data()
    verify_scope(case, data)
    now = timezone.now()
    if data.get("bank_job") and "bank" not in settings.CONNECTIONS:
        BankJob.objects.filter(case=case).delete()
        data.pop("bank_job")
        record(case, data, "System", "Bankanschluss deaktiviert · Abfrage abgebrochen")
    itp = data.get("itp")
    if isinstance(itp, dict) and itp.get("anchor"):
        from .itp import rfc8785, sha

        if itp["anchor"] != sha(rfc8785.dumps(settings.CONNECTIONS.get("itp"))):
            data["itp"] = {"status": "incomplete"}
            bump(case, data)
            record(case, data, "System", "ITP-Vertrauensanker geändert")
            return
    if scope(settings.SECRET_KEY, data, case.digest, case.draft) != case.scope:
        bump(case, data)
        record(case, data, "System", "Regeländerung · neu prüfen")
    elif case.expires and case.expires <= now:
        data.pop("review", None)
        for key in ("callback", "bank"):
            proof = data.get(key)
            if (
                proof
                and proof.get("result") != "no_match"
                and proof["until"] <= now.timestamp()
            ):
                data.pop(key)
        record(case, data, "System", "Nachweis abgelaufen")
    else:
        current = decision(data, now.timestamp())
        if case.route != current.route.value or list(current.reasons) != case.reasons:
            data.pop("review", None)
            record(case, data, "System", "Prüfstatus aktualisiert")


@transaction.atomic
def refresh():
    for case in (
        Case.objects.select_for_update()
        .filter(closed=False, expires__lte=timezone.now())
        .order_by("pk")
    ):
        refresh_locked(case)


def verify_fields(raw, d, keys):
    for k in keys:
        v = field(raw, k, 180)
        if k == "iban":
            v = iban(v)
        if k == "amount":
            v = money(v)
        if v != d["payment"][k]:
            return False
    return True


@transaction.atomic
def change(user, pk, version, action, raw):
    must(action in ROLES, "Unbekannte Aufgabe.")
    require(user, *ROLES[action])
    must(not set(raw) - FIELDS[action], "Unzulässige Eingabefelder.")
    if action == "reconcile":
        system()
    case = Case.objects.select_for_update().get(pk=pk)
    refresh_locked(case)
    if str(version) != str(case.version):
        raise Conflict("Die Akte wurde geändert. Bitte aktuelle Version erneut prüfen.")
    must(not case.closed, "Dieser Vorgang ist abgeschlossen.")
    d = case.data()
    actor = user.username
    now = timezone.now()
    evidence = dict(actor=actor, time=now.isoformat(), scope=case.scope)
    if "source" in FIELDS[action]:
        evidence["source"] = field(raw, "source", 180)
    if action == "payment":
        payment = draft(raw)
        must(payment != d["payment"], "Entwurf ist unverändert.")
        d["payment"] = payment
        d["draft_author"] = actor
        bump(case, d)
        label = "Neuer Zahlungsentwurf · Nachweise entwertet"
    elif action == "assign":
        case.owner = actor
        if raw.get("reminder"):
            try:
                d["reminder"] = (
                    datetime.strptime(field(raw, "reminder"), "%Y-%m-%d")
                    .date()
                    .isoformat()
                )
            except ValueError:
                raise Invalid("Ungültiges Datum.")
        else:
            d.pop("reminder", None)
        label = "Aufgabe übernommen"
    elif action == "report":
        d["incident"] = evidence
        d["contradiction"] = True
        label = "Widerspruch gemeldet"
    elif action in ("sight", "channel"):
        result = field(raw, "result")
        must(result in ("same", "different"), "Vergleich fehlt.")
        if action == "channel":
            must(d.get("erp"), "Bestellung fehlt.")
        ok = result == "same" and (
            action == "channel" or verify_fields(raw, d, ["iban", "amount", "payee"])
        )
        if ok:
            d["sighted" if action == "sight" else "channel"] = evidence
        else:
            d["contradiction"] = evidence
        label = ("Beleg" if action == "sight" else "Versandweg") + (
            " verglichen" if ok else " widersprüchlich"
        )
    elif action == "callback":
        erp = d.get("erp", {})
        must(
            erp.get("contact") and evidence["source"] == erp["contact"],
            "Unabhängig bestätigte Kontaktreferenz aus dem Einkauf erforderlich.",
        )
        evidence["position"] = field(raw, "position")
        ok = (
            verify_fields(raw, d, ["iban", "amount", "payee"])
            and field(raw, "number") == case.number
        )
        if ok:
            evidence["until"] = (now + timedelta(days=7)).timestamp()
            d["callback"] = evidence
        else:
            d["contradiction"] = evidence
        label = "Rückruf bestätigt" if ok else "Widerspruch beim Rückruf"
    elif action == "bank":
        must(not d.get("bank_job"), "Bankprüfung läuft noch.")
        must(
            d.get("erp")
            and field(raw, "payee", 180) == d["erp"]["supplier"]
            and verify_fields(raw, d, ["iban"]),
            "Empfänger aus Bestellung und vollständige Entwurfs-IBAN erforderlich.",
        )
        result = field(raw, "result")
        must(result in {b.value for b in Bank}, "Unbekannte Bankanzeige.")
        must(
            d.get("bank", {}).get("result") != "no_match",
            "Ein negativer Befund bleibt für diesen Entwurf gesperrt.",
        )
        evidence.update(result=result, until=(now + timedelta(hours=24)).timestamp())
        d["bank"] = evidence
        label = "Bankportal · manueller Vermerk"
    elif action == "review":
        require_erp()
        must(
            case.route in (Route.FIRST.value, Route.NORMAL.value)
            and not d.get("review"),
            "Keine ausstehende Gegenprüfung möglich.",
        )
        must(
            actor != d.get("draft_author")
            and all(
                actor != d.get(k, {}).get("actor")
                for k in ("bank", "callback", "sighted", "channel")
            ),
            "Eine andere Person muss prüfen.",
        )
        must(field(raw, "result") in ("same", "different"), "Bankanzeige prüfen.")
        if raw["result"] == "same" and verify_fields(
            raw, d, ["iban", "payee", "amount", "reference", "payment_id"]
        ):
            d["review"] = dict(evidence, until=d["bank"]["until"])
            label = "Entwurf und Bankanzeige gegengeprüft"
        else:
            d["contradiction"] = evidence
            label = "Gegenprüfung widerspricht"
    elif action == "reconcile":
        status = field(raw, "status")
        must(
            status in ("pending", "rejected", "booked", "cancelled"),
            "Journalstatus unbekannt.",
        )
        must(
            verify_fields(
                raw,
                d,
                ["iban", "payee", "amount", "payment_id", "reference", "currency"],
            ),
            "Journal und Entwurf weichen ab. Keine Zuordnung.",
        )
        if status == "booked":
            require_erp()
            must(
                d.get("review", {}).get("scope") == case.scope
                and case.route in (Route.FIRST.value, Route.NORMAL.value),
                "Erst Gegenprüfung abschließen.",
            )
            payment = tag(settings.SECRET_KEY, d["payment"]["payment_id"])
            must(
                not Reservation.objects.filter(payment=payment, active=True)
                .exclude(case=case)
                .exists(),
                "Zahlungs-ID anderweitig reserviert.",
            )
            try:
                _, created = Booking.objects.get_or_create(
                    reference=evidence["source"],
                    defaults=dict(
                        case=case, actor=actor, scope=case.scope, payment=payment
                    ),
                )
            except IntegrityError:
                raise Conflict("Zahlungs-ID bereits gebucht.")
            must(created, "Journalreferenz bereits verwendet.")
            case.closed = True
        d["journal"] = dict(evidence, status=status)
        if status in ("cancelled", "rejected"):
            d.pop("review", None)
        label = "Zahlungsjournal abgeglichen"
    if action not in ("assign", "review", "reconcile"):
        d.pop("review", None)
    return record(case, d, actor, label)


@transaction.atomic
def reserve(user, pk, version, submitted):
    """Checks the final ERP draft inside a lock. A retry can only reuse the same slot."""
    require(user, "Buchhaltung")
    require_erp()
    system()
    c = Case.objects.select_for_update().get(pk=pk)
    refresh_locked(c)
    if str(version) != str(c.version):
        raise Conflict("Veralteter Prüfstand.")
    d = c.data()
    must(
        not c.closed and c.route in (Route.FIRST.value, Route.NORMAL.value),
        "Übergabe nicht möglich.",
    )
    must(not d.get("journal"), "Vorhandenen Journalstatus zuerst klären.")
    must(d.get("review", {}).get("scope") == c.scope, "Gegenprüfung fehlt.")
    must(
        set(submitted) == set(d["payment"]) and draft(submitted) == d["payment"],
        "ERP-Entwurf weicht ab.",
    )
    h = tag(settings.SECRET_KEY, d["payment"]["payment_id"])
    if Booking.objects.filter(payment=h).exists():
        raise Conflict("Zahlungs-ID bereits gebucht.")
    try:
        entry, created = Reservation.objects.get_or_create(
            identity=c.identity,
            active=True,
            defaults=dict(case=c, scope=c.scope, payment=h),
        )
    except IntegrityError:
        raise Conflict("Zahlungs-ID bereits reserviert.")
    if entry.scope != c.scope or entry.case_id != c.pk:
        raise Conflict("Andere Reservierung vorhanden.")
    if created:
        d["reservation"] = dict(id=str(entry.id), scope=c.scope)
        record(c, d, user.username, "ERP-Abgleich · Testreservierung")
    return dict(
        reservation=str(entry.id),
        version=c.version,
        mode="observation",
        payment_authorized=False,
    )
