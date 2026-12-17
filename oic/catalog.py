from .policy import Route
from .services import FIELDS

ROUTES = {
    Route.STOP.value: "Sperre",
    Route.REVIEW.value: "Klärung",
    Route.FIRST.value: "Vier-Augen-Prüfung",
    Route.NORMAL.value: "Regelprozess",
}
REASONS = {
    "FORMAL_OPEN": (
        "Formale Prüfung offen oder abgelehnt · korrigierten Beleg anfordern",
        "F06",
    ),
    "BUYER_CONFLICT": ("Rechnung gehört zu einem anderen Käufer", "F01"),
    "SUPPLIER_OPEN": ("Lieferant noch nicht bestätigt", "F02"),
    "SUPPLIER_CONFLICT": ("Lieferant weicht von der Bestellung ab", "F02"),
    "BUSINESS_OPEN": ("Bestellung oder Leistung fehlt", "F01"),
    "BUSINESS_CONFLICT": ("Fälliger Betrag weicht ab", "F01"),
    "CONSISTENCY_OPEN": ("Sichtprüfung des Belegs steht aus", "F06"),
    "CONSISTENCY_CONFLICT": ("Widerspruch bei Beleg, Entwurf oder Nachweis", "F09"),
    "UNIQUE_OPEN": ("Offenen Posten prüfen", "F08"),
    "UNIQUE_CONFLICT": ("Gleiche Rechnungsnummer mit anderem Inhalt", "F08"),
    "CHANNEL_OPEN": ("Versandweg offen", "F03"),
    "CHANNEL_UNCONFIRMED": ("Versandweg noch nicht bestätigt", "F03"),
    "CHANNEL_CONFLICT": ("Versandweg widersprüchlich", "F03"),
    "DIRECT_CONFLICT": ("Empfänger weicht vom Lieferanten ab", "F09"),
    "DIRECT_OPEN": ("Zahlungsempfänger unklar", "F02"),
    "ACCOUNT_HISTORY_UNKNOWN": ("Kontohistorie fehlt", "F10"),
    "ACCOUNT_REVOKED": ("Widerrufenes Konto", "F10"),
    "FIRST_ACCOUNT_UNCONFIRMED": (
        "Für dieses Konto fehlt eine unabhängige Bestätigung",
        "F04",
    ),
    "CHANGE_CALLBACK_REQUIRED": ("Neue IBAN erfordert einen Rückruf", "F04"),
    "BANK_NO_MATCH": ("Die Bank meldet eine Abweichung beim Empfänger", "F09"),
    "BANK_UNAVAILABLE": ("Die Bank konnte den Abgleich nicht durchführen", "F05"),
    "BANK_PENDING": ("Bankantwort steht aus", "F05"),
    "BANK_CLOSE": ("Empfängername nur teilweise bestätigt", "F05"),
    "FIRST_ACCOUNT": ("Erstkonto benötigt eine zweite Prüfung", "F07"),
    "CHANGED_ACCOUNT": ("Kontowechsel benötigt eine zweite Prüfung", "F07"),
    "APPROVED_ACCOUNT": ("Bestandskonto stimmt überein", "F07"),
    "INVALID_ITP": ("ITP-Nachweis ungültig", "F09"),
    "REQUIRED_ITP_MISSING": ("Vereinbarter ITP-Nachweis fehlt", "B08"),
    "ITP_INCOMPLETE": ("ITP-Nachweis unvollständig", "B08"),
    "ITP_RECENT": ("Schlüssel noch zu neu", "B08"),
    "INCONSISTENT_INPUT": ("ITP-Angaben widersprechen sich", "B08"),
}
LABELS = dict(
    iban="Vollständige IBAN",
    payee="Kontoinhaber",
    amount="Fälliger Betrag in EUR",
    order="Bestellung",
    number="Rechnungsnummer",
    position="Funktion der Auskunftsperson",
    source="Quellenreferenz",
    currency="Währung",
    reference="Verwendungszweck",
    payment_id="Zahlungs-ID",
    due="Fälligkeit",
    supplier="Lieferant",
    buyer="Käufer",
    reminder="Wiedervorlage (optional)",
    result="Ergebnis",
    status="Journalstatus",
)
BANK = {
    "pending": "Antwort steht aus",
    "match": "Übereinstimmung",
    "close": "Nahezu übereinstimmend",
    "no_match": "Keine Übereinstimmung",
    "unavailable": "Prüfung nicht möglich",
}
COMPARE = {"same": "Alle Angaben stimmen überein", "different": "Widerspruch melden"}
JOURNAL = {
    "pending": "Offen",
    "rejected": "Abgewiesen",
    "booked": "Gebucht",
    "cancelled": "Storniert",
}
ACTIONS = {
    "sight": (
        "Beleg abgleichen",
        "F06",
        "Vergleichen Sie Beleg und strukturierte Daten. Bei Unklarheit offen lassen.",
    ),
    "channel": (
        "Versandweg prüfen",
        "F03",
        "Nur eine unabhängig bestätigte Vereinbarung verwenden.",
    ),
    "callback": (
        "Rückruf erfassen",
        "F04",
        "Die Kontodaten vor dem Gespräch ausblenden. Lassen Sie sich alle Angaben nennen.",
    ),
    "bank": (
        "Bankantwort erfassen",
        "F05",
        "Erst bei konkreter Zahlungsabsicht im Bankportal prüfen. Verwenden Sie den erwarteten Namen aus der Bestellung.",
    ),
    "review": (
        "Zweitprüfung durchführen",
        "F07",
        "Prüfen Sie den vollständigen Entwurf und die Bankanzeige selbst. Es wird keine Zahlung ausgelöst.",
    ),
    "payment": (
        "Entwurf ändern",
        "F07",
        "Eine Änderung entwertet die bisherigen Bankbefunde, Rückrufe und Prüfentscheidungen.",
    ),
    "reconcile": (
        "Journal abgleichen",
        "F08",
        "Status im ERP oder Bankjournal nachschlagen. Die Quellenreferenz muss die eindeutige Journal-ID sein.",
    ),
    "assign": (
        "Aufgabe übernehmen",
        "F01",
        "Ordnen Sie sich diese Akte zu. Die Wiedervorlage hat keine Wirkung auf Nachweise.",
    ),
    "report": (
        "Widerspruch melden",
        "F09",
        "Die interne Weitergabe wird gesperrt. Das ERP bleibt bedienbar.",
    ),
    "manual": (
        "PDF erfassen",
        "F06",
        "Nur unterstützte Einzelrechnungen erfassen. Bitte alle Werte vom geschützten Original übernehmen.",
    ),
}
FIELDS_MANUAL = {
    "supplier",
    "buyer",
    "number",
    "order",
    "amount",
    "iban",
    "payee",
    "currency",
    "due",
}


def fields(action, values=None):
    values = values or {}
    for key, label in LABELS.items():
        if key not in (FIELDS_MANUAL if action == "manual" else FIELDS[action]):
            continue
        options = (
            (BANK if action == "bank" else COMPARE)
            if key == "result"
            else JOURNAL
            if key == "status"
            else {}
        )
        if action == "callback" and key == "source":
            label = "Kontaktreferenz aus dem Einkauf"
        yield dict(
            key=key,
            label=label,
            value=values.get(key, ""),
            choices=options.items() if options else None,
            kind="date" if key in ("reminder", "due") else "text",
        )


def describe(c):
    c.title = ROUTES[c.route]
    c.explanations = [REASONS[k] for k in c.reasons]
    c.reason, c.help_id = c.explanations[0]
    return c
