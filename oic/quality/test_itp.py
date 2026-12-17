import json
from datetime import timedelta
from unittest.mock import patch

import rfc8785
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.conf import settings
from django.utils import timezone

from oic.domain import Invalid, decision
from oic.intake import enqueue, work
from oic.itp import digest, encode, inspect
from oic.parser import parse
from oic.services import refresh_locked

from .base import Setup

XML = (settings.BASE / "examples/xrechnung.xml").read_bytes()


def sign(key, payload, issuer=False):
    kid = digest(
        rfc8785.dumps(
            dict(
                kty="OKP", crv="Ed25519", x=encode(key.public_key().public_bytes_raw())
            )
        )
    )["value"]
    header = dict(alg="Ed25519", kid=kid, typ="itp-verification+jws")
    if issuer:
        header.update(typ="itp-envelope+jws", itp_role="issuer", crit=["itp_role"])
    head = encode(rfc8785.dumps(header))
    return head, encode(key.sign((head + "." + payload).encode()))


class Proofs(Setup):
    def setUp(self):
        self.now = timezone.now()
        self.node = Ed25519PrivateKey.generate()
        self.seller = Ed25519PrivateKey.generate()
        self.config = dict(
            verifier="https://node.example/itp",
            key=self.node.public_key().public_bytes_raw().hex(),
            buyer="buyer",
            sellers={
                "seller": dict(
                    name="Example Works GmbH",
                    key=self.seller.public_key().public_bytes_raw().hex(),
                )
            },
        )
        self.core = dict(
            itp="1",
            id="01a18201-84a0-7b2a-9d41-6c1f0e8a5b77",
            type="invoice",
            type_code="380",
            issuer_role="seller",
            issuer="seller",
            issuer_node="https://seller.example",
            seller="seller",
            buyer="buyer",
            recipient="buyer",
            legal_original="document",
            delivery_role="primary",
            sig_algs=["Ed25519"],
            invoice_number="TEST-8053-X",
            issue_date="2026-12-17",
            currency="EUR",
            amount_due="246.00",
            total_with_tax="246.00",
            document=dict(
                content_b64=encode(XML),
                media_type="application/xml",
                digest=digest(XML),
            ),
            transparency_salt=encode(b"0123456789abcdef"),
        )
        self.steps = [dict(step=i, result="pass") for i in range(1, 9)]

    def bundle(self, **params):
        payload = encode(rfc8785.dumps(self.core))
        head, sig = sign(self.seller, payload, True)
        envelope = dict(
            payload=payload,
            signatures=[dict(protected=head, signature=sig)],
            itp_evidence=dict(renditions=[], receipts=[], stamps=[]),
        )
        claims = dict(
            verifier=self.config["verifier"],
            envelope_digest=digest(rfc8785.dumps(self.core)),
            oic_bundle_digest=digest(rfc8785.dumps(envelope)),
            verified_at=self.stamp(0),
            oic_key_bound_at=self.stamp(120),
            results=self.steps,
        )
        claims.update(params)
        body = encode(rfc8785.dumps(claims))
        h, s = sign(self.node, body)
        return dict(envelope=envelope, verification=h + "." + body + "." + s)

    def stamp(self, hours):
        return (self.now - timedelta(hours=hours)).isoformat().replace("+00:00", "Z")

    def status(self, bundle=None, **params):
        obj = self.bundle(**params) if bundle is None else bundle
        return inspect(
            json.dumps(obj).encode(), parse, self.config, self.now.timestamp()
        )["itp"]["status"]

    def test_valid(self):
        self.assertEqual(self.status(), "verified")

    def test_missing_report(self):
        self.assertEqual(self.status(self.bundle()["envelope"]), "incomplete")

    def test_old_report(self):
        self.assertEqual(self.status(verified_at=self.stamp(24)), "incomplete")

    def test_future_report(self):
        self.assertEqual(self.status(verified_at=self.stamp(-1)), "invalid")

    def test_recent_key(self):
        self.assertEqual(self.status(oic_key_bound_at=self.stamp(71)), "recently_bound")
        self.assertEqual(self.status(oic_key_bound_at=self.stamp(72)), "verified")

    def test_invalid_steps(self):
        for index, row in enumerate(self.steps):
            row["result"] = "fail"
            self.assertEqual(self.status(), "invalid" if index < 4 else "incomplete")
            row["result"] = "pass"

    def test_omitted_duplicate_steps(self):
        self.assertEqual(self.status(results=self.steps[:7]), "invalid")
        self.assertEqual(
            self.status(results=self.steps[:7] + self.steps[:1]), "invalid"
        )

    def test_wrong_verifier(self):
        self.assertEqual(self.status(verifier="https://fake.example"), "invalid")

    def test_other_document(self):
        self.core["document"]["digest"] = digest(b"changed")
        self.assertEqual(self.status(), "invalid")

    def test_altered_signed_fields(self):
        for k in (
            "amount_due",
            "total_with_tax",
            "issue_date",
            "invoice_number",
            "buyer",
            "seller",
            "currency",
            "type_code",
            "issuer_role",
        ):
            with patch.dict(self.core, {k: "123"}), self.subTest(field=k):
                self.assertEqual(self.status(), "invalid")

    def test_issuer_key_not_pinned(self):
        obj = self.bundle()
        self.config["sellers"]["seller"]["key"] = "01" * 32
        self.assertEqual(self.status(obj), "invalid")

    def test_report_key_wrong(self):
        obj = self.bundle()
        self.config["key"] = "01" * 32
        self.assertEqual(self.status(obj), "invalid")

    def test_evidence_tamper(self):
        obj = self.bundle()
        obj["envelope"]["itp_evidence"]["receipts"].append("extra")
        self.assertEqual(self.status(obj), "invalid")

    def test_duplicate_json_key(self):
        with self.assertRaises(Invalid):
            inspect(b'{"payload":"a","payload":"b"}', parse, self.config, 0)

    def test_remote_content_never_loaded(self):
        self.core["document"].pop("content_b64")
        self.core["document"]["href"] = "https://example.invalid"
        with self.assertRaises(Invalid):
            self.status()

    def test_no_anchor(self):
        bundle = self.bundle()
        self.config = {}
        self.assertEqual(self.status(bundle), "incomplete")

    def test_wrapped_and_plain_link_same_case(self):
        c = work(enqueue(XML, "plain.xml", "A")[0])
        with self.settings(CONNECTIONS={"itp": self.config}):
            new = work(enqueue(json.dumps(self.bundle()).encode(), "proof.itp", "A")[0])
            self.assertEqual(c.pk, new.pk)
            self.assertEqual(new.data()["itp"]["status"], "verified")
            self.assertEqual(new.sources.count(), 2)
            verdict = decision(new.data(), (self.now + timedelta(days=1)).timestamp())
            self.assertIn("ITP_INCOMPLETE", verdict.reasons)
        refresh_locked(new)
        self.assertIn("ITP_INCOMPLETE", new.reasons)

    def test_invalid_does_not_downgrade_to_plain(self):
        with self.settings(CONNECTIONS={"itp": self.config}):
            obj = self.bundle(verifier="untrusted")
            bad = work(enqueue(json.dumps(obj).encode(), "bad.itp", "A")[0])
            plain = work(enqueue(XML, "plain.xml", "A")[0])
            self.assertEqual(bad.pk, plain.pk)
            self.assertIn("INVALID_ITP", plain.reasons)

    def test_same_envelope_id_different_invoice(self):
        with self.settings(CONNECTIONS={"itp": self.config}):
            first = work(
                enqueue(json.dumps(self.bundle()).encode(), "first.itp", "A")[0]
            )
            xml = XML.replace(b"TEST-8053-X", b"TEST-8053-Y")
            self.core.update(
                invoice_number="TEST-8053-Y",
                document=dict(
                    content_b64=encode(xml),
                    media_type="application/xml",
                    digest=digest(xml),
                ),
            )
            other = work(
                enqueue(json.dumps(self.bundle()).encode(), "other.itp", "A")[0]
            )
            first.refresh_from_db()
            self.assertIn("INVALID_ITP", first.reasons)
            self.assertIn("INVALID_ITP", other.reasons)
