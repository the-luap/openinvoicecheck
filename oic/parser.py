"""Untrusted input boundary. Runs in a separate, offline process."""

import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

from defusedxml.ElementTree import fromstring
from pypdf import PdfReader

LIMIT = 10_000_000


def formal_check(data):
    repo = Path("/opt/kosit")
    if not repo.is_dir():
        return "unavailable"
    with tempfile.TemporaryDirectory() as work:
        Path(work, "input.xml").write_bytes(data)
        proc = subprocess.run(
            [
                "/opt/java/openjdk/bin/java",
                "-Xmx256m",
                "-jar",
                str(repo / "validator.jar"),
                "-s",
                str(repo / "scenarios.xml"),
                "-r",
                str(repo),
                "input.xml",
            ],
            cwd=work,
            timeout=24,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        report = fromstring(
            Path(work, "input-report.xml").read_bytes(), forbid_dtd=True
        )
        valid = (
            report.get("valid") == "true"
            and report.find("{*}assessment/{*}accept") is not None
        )
        return "accepted" if proc.returncode == 0 and valid else "rejected"


def hybrid_report(data):
    root = fromstring(data, forbid_dtd=True)
    reports = root.findall("pdf/report/jobs/job/validationReport")
    return (
        root.tag == "validation"
        and len(reports) == 1
        and reports[0].get("jobEndStatus") == "normal"
        and reports[0].get("isCompliant") == "true"
        and reports[0].get("profileName", "").startswith("PDF/A-3")
        and root.findtext("xml/info/profile") == "urn:cen.eu:en16931:2017"
        and root.findtext("xml/info/rules/failed") == "0"
        and root.find(".//error") is None
        and all(
            [x.get("status") for x in root.findall(p + "summary")] == ["valid"]
            for p in ("", "pdf/", "xml/")
        )
    )


def hybrid_check(data):
    if not Path("/opt/mustang.jar").is_file():
        return "unavailable"
    with tempfile.TemporaryDirectory() as work:
        Path(work, "input.pdf").write_bytes(data)
        proc = subprocess.run(
            [
                "/opt/java/openjdk/bin/java",
                "-Xmx384m",
                "-XX:ActiveProcessorCount=1",
                "-Djava.awt.headless=true",
                "-jar",
                "/opt/mustang.jar",
                "--action",
                "validate",
                "--source",
                "input.pdf",
                "--no-notices",
            ],
            cwd=work,
            timeout=26,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        return (
            "accepted"
            if proc.returncode == 0 and hybrid_report(proc.stdout)
            else "rejected"
        )


def parse_xml(data, hybrid=False):
    root = fromstring(data, forbid_dtd=True)

    def val(path, base=None):
        nodes = (base if base is not None else root).findall(path)
        if len(nodes) > 1:
            raise ValueError("mehrdeutig")
        return (nodes[0].text or "").strip() if nodes else ""

    if root.tag == "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice":
        pay = "{*}LegalMonetaryTotal/{*}PayableAmount"

        def name(role):
            path = "{*}Accounting" + role + "Party/{*}Party/"
            return val(path + "{*}PartyLegalEntity/{*}RegistrationName") or val(
                path + "{*}PartyName/{*}Name"
            )

        result = dict(
            supplier=name("Supplier"),
            buyer=name("Customer"),
            number=val("{*}ID"),
            order=val("{*}OrderReference/{*}ID"),
            payee=val("{*}PayeeParty/{*}PartyName/{*}Name"),
            iban=val("{*}PaymentMeans/{*}PayeeFinancialAccount/{*}ID"),
            due=val("{*}DueDate"),
        )
        if root.find("{*}PayeeParty") is not None and not result["payee"]:
            raise ValueError()
        if (
            val("{*}InvoiceTypeCode") != "380"
            or len(root.findall("{*}PaymentMeans")) != 1
        ):
            raise ValueError()
        issue = val("{*}IssueDate")
        total = val("{*}LegalMonetaryTotal/{*}TaxInclusiveAmount")
        kind = "UBL"
    elif (
        root.tag
        == "{urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100}CrossIndustryInvoice"
    ):
        a = "{*}SupplyChainTradeTransaction/{*}ApplicableHeaderTradeAgreement/"
        s = "{*}SupplyChainTradeTransaction/{*}ApplicableHeaderTradeSettlement/"
        pay = (
            s + "{*}SpecifiedTradeSettlementHeaderMonetarySummation/{*}DuePayableAmount"
        )
        due = val(
            s + "{*}SpecifiedTradePaymentTerms/{*}DueDateDateTime/{*}DateTimeString"
        )
        result = dict(
            supplier=val(a + "{*}SellerTradeParty/{*}Name"),
            buyer=val(a + "{*}BuyerTradeParty/{*}Name"),
            number=val("{*}ExchangedDocument/{*}ID"),
            order=val(a + "{*}BuyerOrderReferencedDocument/{*}IssuerAssignedID"),
            payee=val(s + "{*}PayeeTradeParty/{*}Name"),
            iban=val(
                s
                + "{*}SpecifiedTradeSettlementPaymentMeans/{*}PayeePartyCreditorFinancialAccount/{*}IBANID"
            ),
            due=f"{due[:4]}-{due[4:6]}-{due[6:]}",
        )
        if root.find(s + "{*}PayeeTradeParty") is not None and not result["payee"]:
            raise ValueError()
        if (
            val("{*}ExchangedDocument/{*}TypeCode") != "380"
            or len(root.findall(s + "{*}SpecifiedTradeSettlementPaymentMeans")) != 1
        ):
            raise ValueError()
        total = val(
            s + "{*}SpecifiedTradeSettlementHeaderMonetarySummation/{*}GrandTotalAmount"
        )
        issued = val("{*}ExchangedDocument/{*}IssueDateTime/{*}DateTimeString")
        issue = f"{issued[:4]}-{issued[4:6]}-{issued[6:]}"
        kind = "CII"
    else:
        raise ValueError()
    currency = val(
        "{*}DocumentCurrencyCode" if kind == "UBL" else s + "{*}InvoiceCurrencyCode"
    )
    if root.find(pay).get("currencyID", currency) != currency:
        raise ValueError()
    result.update(amount=val(pay), currency=currency)
    return dict(
        raw=result,
        kind=kind,
        issue=issue,
        total=total,
        formal=None if hybrid else formal_check(data),
    )


def parse(data, ext):
    if not 0 < len(data) <= LIMIT:
        raise ValueError()
    if ext == ".eml":
        mail = BytesParser(policy=policy.default).parsebytes(data)
        parts = [
            p
            for p in mail.walk()
            if p.get_filename() or p.get_content_disposition() == "attachment"
        ]
        if len(parts) != 1:
            raise ValueError()
        ext = Path(parts[0].get_filename() or "").suffix.lower()
        data = parts[0].get_payload(decode=True)
        if not data or len(data) > LIMIT:
            raise ValueError()
    digest = hashlib.sha256(data).hexdigest()
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or any(
            k in reader.root_object for k in ("/OpenAction", "/AA", "/AcroForm")
        ):
            raise ValueError()
        if "/JavaScript" in (
            reader.root_object["/Names"] if "/Names" in reader.root_object else {}
        ):
            raise ValueError()
        if not reader.attachments:
            return dict(manual=True, digest=digest)
        items = [v for name in reader.attachments for v in reader.attachments[name]]
        if len(items) != 1 or len(items[0]) > LIMIT:
            raise ValueError()
        if (
            list(reader.attachments) != ["factur-x.xml"]
            or len(reader.root_object["/AF"]) != 1
        ):
            raise ValueError()
        result = parse_xml(items[0], hybrid=True)
        result["formal"] = hybrid_check(data)
        if result["kind"] != "CII":
            raise ValueError()
        result["kind"] = "Hybrid-PDF · CII"
        text = " ".join(page.extract_text() or "" for page in reader.pages[:10])
        observed = re.findall(r"\bDE(?:\s*\d){20}\b", text)
        result["contradiction"] = any(
            "".join(v.split()) != result["raw"]["iban"].replace(" ", "")
            for v in observed
        )
    elif ext == ".xml":
        result = parse_xml(data)
    else:
        raise ValueError()
    return dict(result, digest=digest)


if __name__ == "__main__":
    try:
        parsed = parse(sys.stdin.buffer.read(LIMIT + 1), sys.argv[1])
        print(json.dumps(parsed))
    except Exception:
        sys.exit(1)
