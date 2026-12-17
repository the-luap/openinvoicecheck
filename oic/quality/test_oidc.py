"""Exercise Authlib, code exchange, PKCE, nonce and ID token validation with no network."""

import hashlib
import json
import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import path
from requests import Response

from oic.access import oidc
from oic.itp import encode

urlpatterns = [path("login/", oidc), path("oidc/callback/", oidc)]
ISSUER = "https://issuer.example"


@override_settings(
    ROOT_URLCONF=__name__,
    OIDC_ID="oic-client",
    OIDC_ISSUER=ISSUER,
    OIDC_SECRET="test",
    HOST="oic.example",
)
class Identity(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.claims = {}
        self.bad_signature = False
        self.no_token = False
        self.transport = patch(
            "requests.adapters.HTTPAdapter.send", side_effect=self.answer
        )
        self.transport.start()
        self.addCleanup(self.transport.stop)

    def answer(self, req, **kwargs):
        now = int(time.time())
        if req.url == ISSUER + "/.well-known/openid-configuration":
            data = dict(
                issuer=ISSUER,
                authorization_endpoint=ISSUER + "/auth",
                token_endpoint=ISSUER + "/token",
                jwks_uri=ISSUER + "/keys",
                id_token_signing_alg_values_supported=["RS256"],
            )
        elif req.url == ISSUER + "/keys":
            pub = self.key.public_key().public_numbers()
            data = {
                "keys": [
                    dict(
                        kty="RSA",
                        use="sig",
                        kid="test",
                        alg="RS256",
                        n=encode(pub.n.to_bytes(256, "big")),
                        e=encode(pub.e.to_bytes(3, "big")),
                    )
                ]
            }
        elif req.url == ISSUER + "/token":
            verifier = parse_qs(req.body)["code_verifier"][0]
            self.challenge = encode(hashlib.sha256(verifier.encode()).digest())
            claims = dict(
                iss=ISSUER,
                sub="person",
                aud="oic-client",
                exp=now + 300,
                iat=now,
                nonce=self.query["nonce"][0],
                amr=["mfa"],
                groups=["OIC-Procurement", "admin"],
            )
            claims.update(self.claims)
            body = (
                encode(b'{"alg":"RS256","kid":"test"}')
                + "."
                + encode(json.dumps(claims).encode())
            )
            sig = self.key.sign(body.encode(), padding.PKCS1v15(), hashes.SHA256())
            data = dict(access_token="sample", token_type="Bearer")
            if not self.no_token:
                data["id_token"] = (
                    body + "." + encode(b"bad" if self.bad_signature else sig)
                )
        else:
            raise AssertionError("Unexpected endpoint")
        resp = Response()
        resp.status_code = 200
        resp._content = json.dumps(data).encode()
        resp.headers["Content-Type"] = "application/json"
        resp.url = req.url
        resp.request = req
        return resp

    def begin(self):
        response = self.client.get("/login/")
        self.assertEqual(response.status_code, 302)
        self.query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(self.query["code_challenge_method"], ["S256"])
        return self.query["state"][0]

    def finish(self, state):
        return self.client.get("/oidc/callback/", {"state": state, "code": "code"})

    def test_pkce_and_roles(self):
        self.assertEqual(self.finish(self.begin()).status_code, 302)
        self.assertEqual(self.challenge, self.query["code_challenge"][0])
        user = User.objects.get()
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["Procurement"])

    def test_replay(self):
        state = self.begin()
        self.assertEqual(self.finish(state).status_code, 302)
        self.assertEqual(self.finish(state).status_code, 403)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_group_revocation(self):
        self.assertEqual(self.finish(self.begin()).status_code, 302)
        self.claims["groups"] = []
        self.assertEqual(self.finish(self.begin()).status_code, 403)
        self.assertFalse(User.objects.get().groups.exists())

    def test_disabled_user(self):
        self.finish(self.begin())
        User.objects.update(is_active=False)
        self.assertEqual(self.finish(self.begin()).status_code, 403)

    def test_unknown_state(self):
        self.begin()
        self.assertEqual(self.finish("bad").status_code, 403)

    def test_token_signature(self):
        self.bad_signature = True
        self.assertEqual(self.finish(self.begin()).status_code, 403)
        self.assertFalse(User.objects.exists())

    def test_missing_id_token(self):
        self.no_token = True
        self.assertEqual(self.finish(self.begin()).status_code, 403)

    def test_mfa_required(self):
        self.claims["amr"] = ["pwd"]
        self.assertEqual(self.finish(self.begin()).status_code, 403)

    def test_invalid_claims(self):
        for key, value in dict(
            nonce="wrong",
            aud="wrong",
            exp=123,
            sub="",
            iss="other",
            groups="OIC-Procurement",
            amr="mfa",
        ).items():
            self.claims = {key: value}
            with self.subTest(claim=key):
                self.assertEqual(self.finish(self.begin()).status_code, 403)
                self.assertFalse(User.objects.exists())
