from dataclasses import replace
from unittest import TestCase
from oic.policy import Account, Bank, Check, Facts, ITP, Route, evaluate

BASE = Facts(supplier=Check.PASS, business=Check.PASS, consistency=Check.PASS,
             unique=Check.PASS, direct=Check.PASS, channel=Check.PASS,
             account=Account.FIRST, bank=Bank.MATCH)


class SafetyRouting(TestCase):
    def expect(self, route, **changes):
        decision = evaluate(replace(BASE, **changes))
        self.assertIs(decision.route, route, decision.reasons)
        self.assertTrue(decision.reasons)

    def test_no_evidence(self):
        self.assertIs(evaluate(Facts()).route, Route.REVIEW)

    def test_full_match_alone_is_insufficient(self):
        self.expect(Route.REVIEW)

    def test_contract_avoids_callback_but_not_approval(self):
        self.expect(Route.FIRST, contract_account=True)

    def test_no_domain_callback_binds_only_invoice(self):
        self.expect(Route.FIRST, callback=True, channel=Check.UNKNOWN)

    def test_match_and_contract_do_not_resolve_unclear_sender(self):
        self.expect(Route.REVIEW, channel=Check.UNKNOWN, contract_account=True)

    def test_new_channel_for_known_account(self):
        self.expect(Route.REVIEW, channel=Check.UNKNOWN, account=Account.ESTABLISHED)

    def test_lookalike(self):
        self.expect(Route.STOP, channel=Check.CONFLICT, contract_account=True)

    def test_first_with_signature_but_no_account_proof(self):
        self.expect(Route.REVIEW, itp=ITP.VERIFIED)

    def test_first_with_itp_even_without_mail_domain(self):
        self.expect(Route.FIRST, itp=ITP.VERIFIED, channel=Check.UNKNOWN, attested_account=True)

    def test_recent_key(self):
        self.expect(Route.REVIEW, itp=ITP.RECENT, callback=True, attested_account=True)

    def test_invalid_is_not_unsigned(self):
        self.expect(Route.STOP, itp=ITP.INVALID, callback=True)

    def test_unavailable_attestation_status(self):
        self.expect(Route.REVIEW, itp=ITP.INCOMPLETE, contract_account=True)

    def test_downgrade(self):
        self.expect(Route.STOP, account=Account.ESTABLISHED, require_itp=True)

    def test_regular_legacy(self):
        self.expect(Route.NORMAL, account=Account.ESTABLISHED)

    def test_account_changed_overrides_itp(self):
        self.expect(Route.REVIEW, itp=ITP.VERIFIED, attested_account=True, account=Account.CHANGED)

    def test_account_changed_and_confirmed(self):
        self.expect(Route.FIRST, callback=True, account=Account.CHANGED)

    def test_revoked_account(self):
        self.expect(Route.STOP, account=Account.REVOKED, callback=True)

    def test_no_history(self):
        self.expect(Route.REVIEW, account=Account.UNKNOWN, callback=True)

    def test_different_payee(self):
        self.expect(Route.STOP, direct=Check.CONFLICT, callback=True)

    def test_perfect_signature_wrong_supplier(self):
        self.expect(Route.STOP, supplier=Check.CONFLICT, itp=ITP.VERIFIED, attested_account=True)

    def test_unverified_legal_entity(self):
        self.expect(Route.REVIEW, supplier=Check.UNKNOWN, callback=True)

    def test_unconfirmed_service(self):
        self.expect(Route.REVIEW, business=Check.UNKNOWN, contract_account=True)

    def test_xml_and_pdf_disagree(self):
        self.expect(Route.STOP, consistency=Check.CONFLICT, itp=ITP.VERIFIED, attested_account=True)

    def test_incomplete_ocr(self):
        self.expect(Route.REVIEW, consistency=Check.UNKNOWN, callback=True)

    def test_payment_already_marked(self):
        self.expect(Route.STOP, unique=Check.CONFLICT, account=Account.ESTABLISHED)

    def test_bank_no(self):
        self.expect(Route.STOP, bank=Bank.NO_MATCH, callback=True)

    def test_bank_close(self):
        self.expect(Route.REVIEW, bank=Bank.CLOSE, contract_account=True)

    def test_bank_unavailable(self):
        self.expect(Route.REVIEW, bank=Bank.UNAVAILABLE, account=Account.ESTABLISHED)

    def test_no_bank_result_at_intake(self):
        self.expect(Route.REVIEW, bank=Bank.PENDING, itp=ITP.VERIFIED, attested_account=True)

    def test_malformed_type(self):
        with self.assertRaises(TypeError):
            evaluate(replace(BASE, contract_account='false'))

    def test_contradiction_wins_and_reasons_kept(self):
        result = evaluate(replace(BASE, business=Check.UNKNOWN, bank=Bank.NO_MATCH))
        self.assertEqual(result.route, Route.STOP)
        self.assertIn('BUSINESS_OPEN', result.reasons)
        self.assertIn('BANK_NO_MATCH', result.reasons)
