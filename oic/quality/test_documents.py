"""Synthetic hybrid invoices, visible payment details and validator contracts."""

import io
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from django.test import SimpleTestCase
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject

from oic.acceptance import XML, A, B
from oic.domain import sha
from oic.parser import formal_check, hybrid_check, parse

from .test_intake import REPORT, mail

CII = b"""<CrossIndustryInvoice xmlns="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100">
<ExchangedDocument><ID>C-001</ID><TypeCode>380</TypeCode>
<IssueDateTime><DateTimeString>20261215</DateTimeString></IssueDateTime></ExchangedDocument>
<SupplyChainTradeTransaction>
<ApplicableHeaderTradeAgreement>
  <SellerTradeParty><Name>Example Works GmbH</Name></SellerTradeParty>
  <BuyerTradeParty><Name>Example Procurement GmbH</Name></BuyerTradeParty>
  <BuyerOrderReferencedDocument><IssuerAssignedID>8053</IssuerAssignedID></BuyerOrderReferencedDocument>
</ApplicableHeaderTradeAgreement>
<ApplicableHeaderTradeSettlement>
  <InvoiceCurrencyCode>EUR</InvoiceCurrencyCode>
  <SpecifiedTradeSettlementPaymentMeans><PayeePartyCreditorFinancialAccount>
    <IBANID>DE89370400440532013000</IBANID>
  </PayeePartyCreditorFinancialAccount></SpecifiedTradeSettlementPaymentMeans>
  <SpecifiedTradePaymentTerms><DueDateDateTime><DateTimeString>20270131</DateTimeString></DueDateDateTime></SpecifiedTradePaymentTerms>
  <SpecifiedTradeSettlementHeaderMonetarySummation>
    <GrandTotalAmount>300.00</GrandTotalAmount>
    <DuePayableAmount>246.00</DuePayableAmount>
  </SpecifiedTradeSettlementHeaderMonetarySummation>
</ApplicableHeaderTradeSettlement>
</SupplyChainTradeTransaction></CrossIndustryInvoice>"""


def hybrid(visible, content=CII, name="factur-x.xml"):
    """Build a real PDF text layer and an associated XML file, without PDF/A claims."""
    doc = PdfWriter()
    page = doc.add_blank_page(width=600, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 25 720 Td ({visible}) Tj ET".encode())
    page[NameObject("/Contents")] = stream
    attachment = doc.add_attachment(name, content)
    doc.root_object[NameObject("/AF")] = ArrayObject(
        [attachment.pdf_object.indirect_reference]
    )
    output = io.BytesIO()
    doc.write(output)
    return output.getvalue()


class Documents(SimpleTestCase):
    def test_partial_payment_and_dates(self):
        result = parse(CII, ".xml")
        self.assertEqual(result["kind"], "CII")
        self.assertEqual(result["issue"], "2026-12-15")
        self.assertEqual(result["raw"]["due"], "2027-01-31")
        self.assertEqual(result["total"], "300.00")
        self.assertEqual(result["raw"]["amount"], "246.00")

    def test_unidentified_payee_is_not_inferred(self):
        for xml in (
            CII.replace(
                b"<InvoiceCurrencyCode>", b"<PayeeTradeParty/><InvoiceCurrencyCode>"
            ),
            XML.replace(b"<a:PaymentMeans>", b"<a:PayeeParty/><a:PaymentMeans>"),
        ):
            with self.assertRaises(ValueError):
                parse(xml, ".xml")

    def test_cii_missing_or_multiple_payment_methods(self):
        for xml in (
            CII.replace(b"SpecifiedTradeSettlementPaymentMeans", b"Missing"),
            CII.replace(
                b"<InvoiceCurrencyCode>",
                b"<SpecifiedTradeSettlementPaymentMeans/><InvoiceCurrencyCode>",
            ),
            CII.replace(b">380<", b">381<"),
        ):
            with self.assertRaises(ValueError):
                parse(xml, ".xml")

    @patch("oic.parser.hybrid_check", return_value="accepted")
    def test_matching_pdf_text_and_embedded_invoice(self, validator):
        data = hybrid("IBAN DE89 3704 0044 0532 0130 00")
        result = parse(mail(("invoice.pdf", data)), ".eml")
        validator.assert_called_once_with(data)
        self.assertEqual(result["digest"], sha(data))
        self.assertEqual(result["kind"], "Hybrid PDF · CII")
        self.assertEqual(result["raw"]["iban"], A)
        self.assertFalse(result["contradiction"])

    @patch("oic.parser.hybrid_check", return_value="accepted")
    def test_even_one_different_visible_account_is_a_conflict(self, validator):
        result = parse(hybrid(f"{A} / {B}"), ".pdf")
        self.assertEqual(result["formal"], "accepted")
        self.assertTrue(result["contradiction"])

    @patch("oic.parser.hybrid_check", return_value="rejected")
    def test_formal_rejection_survives_matching_text(self, validator):
        result = parse(hybrid(A), ".pdf")
        self.assertFalse(result["contradiction"])
        self.assertEqual(result["formal"], "rejected")

    def test_wrong_attachment_name(self):
        with self.assertRaises(ValueError):
            parse(hybrid(A, name="other.xml"), ".pdf")

    @patch("oic.parser.hybrid_check", return_value="accepted")
    def test_ubl_is_not_a_cii_attachment(self, validator):
        with self.assertRaises(ValueError):
            parse(hybrid(A, XML), ".pdf")

    def test_empty_unknown_and_unrelated_documents(self):
        for raw, ext in (
            (b"", ".pdf"),
            (b"<other/>", ".xml"),
            (XML, ".txt"),
            (mail(("empty.xml", b"")), ".eml"),
        ):
            with self.subTest(ext=ext), self.assertRaises(ValueError):
                parse(raw, ext)


class ValidatorContracts(SimpleTestCase):
    """Substitute only the Java boundary. Real executables run in checks/validators.sh."""

    def kosit(self, report, code=0):
        def validate(cmd, *, cwd, timeout, **kwargs):
            self.assertEqual(Path(cwd, "input.xml").read_bytes(), XML)
            self.assertLess(timeout, 32)
            Path(cwd, "input-report.xml").write_bytes(report)
            return CompletedProcess(cmd, code)

        with (
            patch.object(Path, "is_dir", return_value=True),
            patch("oic.parser.subprocess.run", side_effect=validate),
        ):
            return formal_check(XML)

    def test_kosit_acceptance_requires_both_flags_and_successful_exit(self):
        report = b'<report xmlns="urn:test" valid="true"><assessment><accept/></assessment></report>'
        self.assertEqual(self.kosit(report), "accepted")
        self.assertEqual(self.kosit(report, 1), "rejected")
        self.assertEqual(self.kosit(report.replace(b"true", b"false")), "rejected")
        self.assertEqual(self.kosit(report.replace(b"accept", b"reject")), "rejected")

    def test_mustang_sees_original_pdf_and_requires_clean_exit(self):
        data = hybrid(A)

        def validate(cmd, *, cwd, timeout, **kwargs):
            self.assertEqual(Path(cwd, "input.pdf").read_bytes(), data)
            self.assertLess(timeout, 32)
            return CompletedProcess(cmd, code, stdout=REPORT)

        with (
            patch.object(Path, "is_file", return_value=True),
            patch("oic.parser.subprocess.run", side_effect=validate),
        ):
            for code, expected in ((0, "accepted"), (1, "rejected")):
                self.assertEqual(hybrid_check(data), expected)

    def test_missing_validators_have_no_positive_default(self):
        with (
            patch.object(Path, "is_file", return_value=False),
            patch.object(Path, "is_dir", return_value=False),
        ):
            self.assertEqual(hybrid_check(b"pdf"), "unavailable")
            self.assertEqual(formal_check(XML), "unavailable")
