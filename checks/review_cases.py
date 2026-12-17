"""Reproducible technical review cases with synthetic evidence.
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

    # Both drafts have identical flags, but only draft A has a callback.
    for draft, account_ref in (("A", "ACCOUNT-A"), ("B", "ACCOUNT-B")):
        unchecked = replace(BASE, account=Account.CHANGED, callback=True)
        scoped = replace(unchecked, callback=(account_ref == "ACCOUNT-A"))
        print(draft, account_ref, "unchecked", evaluate(unchecked).route.value,
              "with scoped evidence", evaluate(scoped).route.value)
    # The application must bind all fields, evidence and approvals together.


if __name__ == "__main__":
    run()
