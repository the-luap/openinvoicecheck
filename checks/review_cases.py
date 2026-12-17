"""Reproduzierbare Beispiele aus dem technischen Review. Nur fiktive Befunde.
Python 3.10+ | python3 -B -m checks.review_cases
"""
from dataclasses import replace
from oic.policy import Account, Bank, Check, Facts, ITP, Route, evaluate

BASE = Facts(supplier=Check.PASS, business=Check.PASS, consistency=Check.PASS,
             unique=Check.PASS, direct=Check.PASS, channel=Check.PASS,
             account=Account.FIRST, bank=Bank.MATCH)
CASES = (
    ("01", {}, Route.REVIEW, "FIRST_ACCOUNT_UNCONFIRMED"),
    ("02", dict(itp=ITP.VERIFIED), Route.REVIEW, "FIRST_ACCOUNT_UNCONFIRMED"),
    ("03", dict(itp=ITP.VERIFIED, attested_account=True, channel=Check.UNKNOWN),
     Route.FIRST, "FIRST_ACCOUNT"),
    ("04", dict(callback=True), Route.FIRST, "FIRST_ACCOUNT"),
    ("05", dict(account=Account.ESTABLISHED), Route.NORMAL, "APPROVED_ACCOUNT"),
    ("06", dict(account=Account.CHANGED, itp=ITP.VERIFIED, attested_account=True),
     Route.REVIEW, "CHANGE_CALLBACK_REQUIRED"),
    ("07", dict(callback=True, bank=Bank.NO_MATCH), Route.STOP, "BANK_NO_MATCH"),
    ("08", dict(account=Account.ESTABLISHED, require_itp=True),
     Route.STOP, "REQUIRED_ITP_MISSING"),
    ("09", dict(account=Account.ESTABLISHED, bank=Bank.UNAVAILABLE),
     Route.REVIEW, "BANK_UNAVAILABLE"),
    ("10", dict(itp=ITP.VERIFIED, consistency=Check.CONFLICT, contract_account=True),
     Route.STOP, "CONSISTENCY_CONFLICT"),
)


def run():
    for label, overrides, route, reason in CASES:
        actual = evaluate(replace(BASE, **overrides))
        if (actual.route, actual.reasons) != (route, (reason,)):
            raise AssertionError((label, actual))
        print(label, actual.route.value.ljust(13), reason)

    # Gedankenexperiment zur Systemgrenze. Beide Aufträge haben dieselben
    # abstrakten Flags. Nur für Entwurf A ist der Rückruf belegt.
    for draft, account_ref in (("A", "KONTO-A"), ("B", "KONTO-B")):
        unchecked = replace(BASE, account=Account.CHANGED, callback=True)
        scoped = replace(unchecked, callback=(account_ref == "KONTO-A"))
        print(draft, account_ref, "ungeprüft", evaluate(unchecked).route.value,
              "bei korrekter Zuordnung", evaluate(scoped).route.value)
    # Der Vergleich demonstriert nur den Bedarf für eine Bindung.
    # In der Anwendung müssen alle Felder des Zahlungsentwurfs, Nachweise
    # und Freigaben zusammenpassen. Hier gibt es keine Persistenz.


if __name__ == "__main__":
    run()
