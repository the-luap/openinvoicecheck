"""Offline ITP Core -00 subset, direct issuer and a separately pinned verification node."""

import base64
import hashlib
import json
from datetime import datetime
from uuid import UUID

import rfc8785
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .domain import Invalid, money, must, sha

BAD = "ITP · Nachweis ungültig oder Profil nicht unterstützt. B08 prüfen."


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def decode(value):
    raw = base64.b64decode(
        value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
    )
    must(encode(raw) == value, BAD)
    return raw


def digest(raw):
    return {"alg": "sha-256", "value": encode(hashlib.sha256(raw).digest())}


def unique(pairs):
    result = dict(pairs)
    must(len(result) == len(pairs), BAD)
    return result


def loads(raw):
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    must(type(obj) is dict, BAD)
    rfc8785.dumps(obj)
    return obj


def signed(protected, payload, signature, key, role):
    raw = bytes.fromhex(key)
    kid = digest(rfc8785.dumps({"kty": "OKP", "crv": "Ed25519", "x": encode(raw)}))[
        "value"
    ]
    expected = dict(alg="Ed25519", kid=kid, typ="itp-verification+jws")
    if role == "issuer":
        expected.update(typ="itp-envelope+jws", itp_role="issuer", crit=["itp_role"])
    must(loads(decode(protected)) == expected, BAD)
    Ed25519PublicKey.from_public_bytes(raw).verify(
        decode(signature), (protected + "." + payload).encode("ascii")
    )


def unwrap(raw):
    bundle = loads(raw)
    if "envelope" in bundle:
        must(set(bundle) == {"envelope", "verification"}, BAD)
        envelope = bundle["envelope"]
    else:
        envelope = bundle
    must(set(envelope) == {"payload", "signatures", "itp_evidence"}, BAD)
    payload = decode(envelope["payload"])
    core = loads(payload)
    doc = core["document"]
    content = decode(doc["content_b64"])
    ext = {"application/xml": ".xml", "application/pdf": ".pdf"}[doc["media_type"]]
    return envelope, bundle.get("verification"), core, content, ext


def timestamp(value):
    must(value.endswith("Z"), BAD)
    return datetime.fromisoformat(value).timestamp()


def evaluate(envelope, report, core, content, parsed, config, now):
    payload = decode(envelope["payload"])
    raw = parsed["raw"]
    must(
        rfc8785.dumps(core) == payload
        and core["document"]["digest"] == digest(content)
        and parsed["digest"] == sha(content),
        BAD,
    )
    must(
        core["itp"] == "1"
        and UUID(core["id"]).version == 7
        and core["type"] == "invoice"
        and core["type_code"] == "380"
        and core["legal_original"] == "document"
        and core["delivery_role"] == "primary",
        BAD,
    )
    must(
        core["issuer_role"] == "seller"
        and core["issuer"] == core["seller"]
        and core["buyer"] == core["recipient"]
        and core["sig_algs"] == ["Ed25519"],
        BAD,
    )
    must(
        not set(core).intersection(("agent", "authorization", "attachments"))
        and "href" not in core["document"],
        BAD,
    )
    must(
        core["invoice_number"] == raw["number"]
        and core["currency"] == raw["currency"]
        and money(core["amount_due"]) == money(raw["amount"])
        and core["issue_date"] == parsed["issue"]
        and money(core["total_with_tax"]) == money(parsed["total"]),
        BAD,
    )
    must(
        len(decode(core["transparency_salt"])) >= 16
        and core["issuer_node"].startswith("https://"),
        BAD,
    )
    evidence = envelope["itp_evidence"]
    must(
        set(evidence) == {"renditions", "receipts", "stamps"}
        and all(isinstance(v, list) for v in evidence.values()),
        BAD,
    )
    must(
        isinstance(envelope["signatures"], list)
        and 1 <= len(envelope["signatures"]) <= 8,
        BAD,
    )
    if not config or core["seller"] not in config["sellers"]:
        return {"status": "incomplete"}
    seller = config["sellers"][core["seller"]]
    must(config["buyer"] == core["buyer"] and seller["name"] == raw["supplier"], BAD)
    for entry in envelope["signatures"]:
        try:
            must(set(entry) == {"protected", "signature"}, BAD)
            signed(
                entry["protected"],
                envelope["payload"],
                entry["signature"],
                seller["key"],
                "issuer",
            )
            break
        except (ValueError, TypeError, KeyError, InvalidSignature):
            continue
    else:
        raise Invalid(BAD)
    if report is None:
        return {"status": "incomplete"}
    header, body, sig = report.split(".")
    signed(header, body, sig, config["key"], "node")
    claims = loads(decode(body))
    # The standard digest covers only the core. Bind the evidence and signature set too.
    must(
        claims["verifier"] == config["verifier"]
        and claims["envelope_digest"] == digest(payload)
        and claims["oic_bundle_digest"] == digest(rfc8785.dumps(envelope)),
        BAD,
    )
    verified = timestamp(claims["verified_at"])
    bound = timestamp(claims["oic_key_bound_at"])
    must(0 < bound <= verified <= now, BAD)
    results = claims["results"]
    must(
        isinstance(results, list)
        and len(results) == 8
        and all(type(x["step"]) is int for x in results),
        BAD,
    )
    steps = {x["step"]: x["result"] for x in results}
    must(
        set(steps) == set(range(1, 9))
        and all(x in ("pass", "fail", "not-applicable") for x in steps.values()),
        BAD,
    )
    if any(steps[i] == "fail" for i in range(1, 5)):
        return {"status": "invalid"}
    if verified + 86400 <= now or any(x != "pass" for x in steps.values()):
        return {"status": "incomplete"}
    return dict(
        status="recently_bound" if verified - bound < 72 * 3600 else "verified",
        until=verified + 86400,
        anchor=sha(rfc8785.dumps(config)),
        id=core["id"],
        bundle=sha(rfc8785.dumps(envelope)),
        core=sha(payload),
    )


def inspect(raw, parse, config, now):
    try:
        envelope, report, core, content, ext = unwrap(raw)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise Invalid(BAD) from None
    result = parse(content, ext)
    must("raw" in result and result.get("digest") == sha(content), BAD)
    try:
        result["itp"] = evaluate(envelope, report, core, content, result, config, now)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        InvalidSignature,
        OverflowError,
        RecursionError,
    ):
        result["itp"] = {"status": "invalid"}
    return result
