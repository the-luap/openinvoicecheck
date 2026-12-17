"""Normalize data and derive findings without database access."""

import hashlib
import hmac
import json
import re
from datetime import date
from decimal import Decimal

from .legacy import canonical as canonical_label
from .policy import ITP, Account, Bank, Check, Decision, Facts, Route, evaluate

RULE = "0.2"


class Invalid(ValueError):
    pass


class Conflict(Invalid):
    pass


def must(ok, message):
    if not ok:
        raise Invalid(message)


def canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tag(secret, *parts):
    return hmac.digest(secret.encode(), canonical(parts), "sha256").hex()


def field(data, key, size=100):
    value = data.get(key, "")
    must(
        isinstance(value, str)
        and 0 < len(value.strip()) <= size
        and value.strip().isprintable(),
        f"Field {key} is missing or invalid.",
    )
    return value.strip()


def money(value):
    must(
        isinstance(value, str)
        and re.fullmatch(r"[0-9]{1,12}([.,]\d{1,2})?", value, re.ASCII),
        "Enter the amount without thousands separators.",
    )
    amount = Decimal(value.replace(",", "."))
    must(amount > 0, "Only positive amounts are supported.")
    return f"{amount:.2f}"


LENGTHS = dict(
    DE=22,
    AT=20,
    BE=16,
    BG=22,
    CH=21,
    CY=28,
    CZ=24,
    DK=18,
    EE=20,
    ES=24,
    FI=18,
    FR=27,
    GB=22,
    GR=27,
    HR=21,
    HU=28,
    IE=22,
    IS=26,
    IT=27,
    LI=21,
    LT=20,
    LU=20,
    LV=21,
    MT=31,
    NL=18,
    NO=15,
    PL=28,
    PT=25,
    RO=24,
    SE=24,
    SI=19,
    SK=24,
)


def iban(value):
    must(isinstance(value, str) and value.isascii(), "Invalid IBAN characters.")
    v = value.upper().replace(" ", "")
    must(
        len(v) == LENGTHS.get(v[:2])
        and re.fullmatch("[A-Z]{2}[0-9]{2}[0-9A-Z]+", v)
        and (not v.startswith("DE") or v[2:].isdigit()),
        "Unsupported IBAN format.",
    )
    digits = "".join(str(ord(x) - 55) if x.isalpha() else x for x in v[4:] + v[:4])
    must(int(digits) % 97 == 1, "Invalid IBAN checksum.")
    return v


def invoice(raw):
    out = {
        key: field(raw, key, size)
        for key, size in (
            ("supplier", 180),
            ("buyer", 180),
            ("number", 100),
            ("order", 80),
            ("currency", 3),
        )
    }
    out["payee"] = field(raw, "payee", 180) if raw.get("payee") else out["supplier"]
    out["iban"] = iban(raw.get("iban"))
    out["amount"] = money(raw.get("amount"))
    must(out["currency"] == "EUR", "Only EUR is supported in the pilot.")
    try:
        out["due"] = date.fromisoformat(field(raw, "due")).isoformat()
    except ValueError:
        raise Invalid("Due date must use YYYY-MM-DD.")
    return out


def draft(raw):
    return dict(
        iban=iban(raw.get("iban")),
        amount=money(raw.get("amount")),
        payee=field(raw, "payee", 180),
        reference=field(raw, "reference"),
        payment_id=field(raw, "payment_id"),
        currency=field(raw, "currency", 3),
        due=field(raw, "due"),
    )


def scope(secret, data, doc_hash, version):
    return tag(
        secret,
        RULE,
        doc_hash,
        version,
        data["invoice"],
        data["payment"],
        data.get("erp"),
        data.get("revision"),
        *([data["itp"]] if data.get("itp") else []),
    )


def compare(a, b):
    if not a or not b:
        return Check.UNKNOWN
    return Check.PASS if a == b else Check.CONFLICT


def decision(d, now):
    inv, p, e = d["invoice"], d["payment"], d.get("erp", {})
    acc = Account.UNKNOWN
    if e:
        if e["status"] == "revoked":
            acc = Account.REVOKED
        elif e["status"] == "first":
            acc = Account.FIRST
        elif e["account"] != p["iban"]:
            acc = Account.CHANGED
        elif e["status"] == "paid" and e["proof"]:
            acc = Account.ESTABLISHED
        else:
            acc = Account.FIRST
    consistency = Check.PASS
    if (
        any(p[k] != inv[k] for k in ("iban", "payee", "amount", "currency", "due"))
        or p["reference"] != inv["number"]
        or d.get("contradiction")
    ):
        consistency = Check.CONFLICT
    elif not d.get("sighted"):
        consistency = Check.UNKNOWN
    bank = d.get("bank", {})
    result = Bank(bank.get("result", "pending"))
    if bank and result != Bank.NO_MATCH and bank["until"] <= now:
        result = Bank.PENDING
    callback = d.get("callback", {}).get("until", 0) > now
    business = compare(e.get("amount"), inv["amount"])
    if business != Check.CONFLICT and e.get("received") != "yes":
        business = Check.UNKNOWN
    itp = d.get("itp")
    status = ITP.INCOMPLETE if itp else ITP.ABSENT
    if isinstance(itp, dict):
        status = ITP(itp["status"])
        if status == ITP.VERIFIED and itp.get("until", 0) <= now:
            status = ITP.INCOMPLETE
    facts = Facts(
        supplier=compare(e.get("supplier"), inv["supplier"]),
        business=business,
        consistency=consistency,
        unique=Check.CONFLICT if d.get("duplicate") else Check.PASS,
        direct=compare(inv["supplier"], inv["payee"]),
        channel=Check.PASS if d.get("channel") else Check.UNKNOWN,
        account=acc,
        bank=result,
        callback=callback,
        contract_account=bool(
            e and e["status"] == "contract" and e["account"] == p["iban"] and e["proof"]
        ),
        require_itp=e.get("itp") == "yes",
        itp=status,
    )
    verdict = evaluate(facts)
    if (
        d.get("formal", "unavailable") in ("rejected", "unavailable")
        and canonical_label(d.get("kind")) != "Sample data"
    ):
        unresolved = (
            verdict.reasons if verdict.route in (Route.STOP, Route.REVIEW) else ()
        )
        verdict = Decision(
            Route.STOP if verdict.route == Route.STOP else Route.REVIEW,
            unresolved + ("FORMAL_OPEN",),
        )
    if d.get("buyer_conflict"):
        return Decision(Route.STOP, ("BUYER_CONFLICT",) + verdict.reasons)
    return verdict
