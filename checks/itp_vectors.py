"""Reproduziert die EUR- und JPY-Beispiele aus ITP Core -00, Anhang C.

Nur für diese zwei bekannten Testfälle mit öffentlichen Testschlüsseln.
Quelle https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#appendix-C
"""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from hashlib import sha256
import hmac
import json
from pathlib import Path
import unittest

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def b64(data: bytes) -> str:
    return urlsafe_b64encode(data).decode('ascii').rstrip('=')


def compact(fields: dict) -> bytes:
    # Nur die ASCII-Testdaten dieses Anhangs. Kein allgemeiner JCS-Encoder.
    return json.dumps(fields, sort_keys=True, separators=(',', ':')).encode('ascii')


class Examples(unittest.TestCase):
    def test_appendix_c(self):
        data = json.loads(Path(__file__).with_name('itp-core-00.json').read_text('utf-8'))
        self.assertEqual([x['currency'] for x in data], ['EUR', 'JPY'])
        for index, row in enumerate(data):
            with self.subTest(currency=row['currency']):
                pk = bytes.fromhex(row['public_key_hex'])
                key = Ed25519PublicKey.from_public_bytes(pk)
                jwk = dict(crv='Ed25519', kty='OKP', x=b64(pk))
                thumbprint = b64(sha256(compact(jwk)).digest())
                header = compact(dict(alg='Ed25519', crit=['itp_role'], itp_role='issuer',
                                      kid=thumbprint, typ='itp-envelope+jws'))
                example = ('example', 'example 2')[index]
                document = f'<Invoice>{example}</Invoice>'.encode('ascii')
                doc_hash = b64(sha256(document).digest())
                self.assertEqual(doc_hash, row['document_digest'])
                salt = bytes(range(32 * index, 32 * (index + 1)))
                fields = dict(
                    itp='1', type='invoice', type_code='380', id=row['uuid'],
                    invoice_number=row['invoice_number'], issue_date='2026-10-28',
                    issuer_role='seller', issuer=row['issuer'], seller=row['issuer'],
                    buyer=row['buyer'], recipient=row['buyer'], delivery_role='primary',
                    currency=row['currency'], amount_due=row['amount'], total_with_tax=row['amount'],
                    issuer_node='https://node.example.com/itp', sig_algs=['Ed25519'],
                    legal_original='document', transparency_salt=b64(salt),
                    document=dict(content_b64=b64(document), media_type='application/xml',
                                  digest=dict(alg='sha-256', value=doc_hash)),
                )
                for name in ('issue_tz', 'issuer_participant_document'):
                    if name in row:
                        fields[name] = row[name]
                payload = compact(fields)
                digest = sha256(payload).digest()
                self.assertEqual(b64(digest), row['envelope_digest'])
                self.assertEqual(b64(hmac.digest(salt, digest, 'sha256')), row['commitment'])
                signature = urlsafe_b64decode(row['signature'] + '==')
                prefix = b64(header) + '.'
                key.verify(signature, (prefix + b64(payload)).encode('ascii'))
                with self.assertRaises(InvalidSignature):
                    key.verify(signature, (prefix + b64(payload + b' ')).encode('ascii'))
                print(row['currency'], 'OK', row['envelope_digest'])


if __name__ == '__main__':
    unittest.main()
