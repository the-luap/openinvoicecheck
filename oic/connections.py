"""Opt-in pilot connections. No URLs, recipients or credentials from invoices."""

import imaplib
import json
import re
import ssl
from datetime import timedelta

import requests
from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .access import require
from .domain import Conflict, Invalid, must, sha, tag
from .erp import apply_csv
from .intake import enqueue
from .models import BankJob, Case, ConnectionState
from .services import erp_current, record, refresh_locked, require_erp

BAV = "https://api.iban.com/clients/api/verify/v4/"


def fetch(method, url, limit, **options):
    with requests.Session() as client:
        client.trust_env = False
        with client.request(
            method, url, allow_redirects=False, stream=True, **options
        ) as response:
            must(response.status_code == 200, "Service unavailable.")
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                must(len(content) <= limit, "Response too large.")
            return bytes(content)


def orders(config, state):
    csv = fetch(
        "GET",
        config["url"],
        2_000_000,
        timeout=(5, 25),
        headers={"Authorization": "Bearer " + config["token"], "Accept": "text/csv"},
    )
    apply_csv(csv, "ERP · HTTPS")


def ok(reply):
    status, data = reply
    must(status == "OK", "IMAP error.")
    return data


def mailbox(config, state):
    with imaplib.IMAP4_SSL(
        config["host"], 993, ssl_context=ssl.create_default_context(), timeout=20
    ) as box:
        ok(box.login(config["user"], config["password"]))
        ok(box.select("INBOX", readonly=True))
        validity = int(box.response("UIDVALIDITY")[1][0])
        identity = tag(settings.SECRET_KEY, config["host"], config["user"], validity)
        last = state.cursor["last"] if state.cursor.get("id") == identity else 0
        data = ok(box.uid("search", None, "UID", f"{last + 1}:*"))[0]
        for uid in sorted({int(x) for x in data.split() if int(x) > last})[:20]:
            info = ok(box.uid("fetch", str(uid), "(UID RFC822.SIZE)"))[0]
            size = int(re.search(rb"RFC822.SIZE (\d+)", info)[1])
            must(0 < size <= 10_000_000, "Message too large.")
            header, raw = ok(box.uid("fetch", str(uid), "(UID BODY.PEEK[])"))[0]
            must(
                len(raw) == size and int(re.search(rb"\bUID (\d+)", header)[1]) == uid,
                "Message changed.",
            )
            with transaction.atomic():
                enqueue(raw, f"INBOX-{uid}.eml", "IMAP")
                state.cursor = {"id": identity, "last": uid}
                state.save()


def verify_account(key, iban, name):
    body = {"IBAN": iban, "name": name}
    raw = fetch(
        "POST", BAV, 32768, timeout=(5, 180), headers={"X-API-Key": key}, json=body
    )
    obj = json.loads(raw)
    query, result, error = obj["query"], obj["result"], obj["error"]
    must(
        query["success"] is True and all(query[k] == v for k, v in body.items()),
        "Response does not match.",
    )
    match = result["name_match"]
    if match == "yes" and result["valid"] is True and error == "":
        return "match", sha(raw)
    if match == "no" or error == "NAME_NOT_MATCH":
        return "no_match", sha(raw)
    if match == "partial" or error == "NAME_PARTIAL_MATCH":
        return "close", sha(raw)
    raise Invalid("No conclusive result.")


@transaction.atomic
def queue_bank(user, pk, version, consent):
    require(user, "Accounts Payable")
    must(
        "bank" in settings.CONNECTIONS and consent == "yes",
        "Transmission not confirmed.",
    )
    require_erp()
    case = Case.objects.select_for_update().get(pk=pk)
    refresh_locked(case)
    if str(case.version) != str(version):
        raise Conflict("Version out of date.")
    d = case.data()
    must(
        not case.closed
        and case.route != "BLOCKED"
        and d.get("erp")
        and not d.get("journal")
        and not d.get("bank_job"),
        "Bank check unavailable for this case.",
    )
    job = BankJob.objects.create(case=case, actor=user.username, scope=case.scope)
    d["bank_job"] = str(job.token)
    d.pop("review", None)
    d.pop("bank", None)
    record(case, d, user.username, "BAV · Check requested")


def process_bank(config, state):
    # No automatic repeat after a crash. A request may already have been billed.
    with transaction.atomic():
        job = (
            BankJob.objects.select_for_update(skip_locked=True)
            .order_by("created")
            .first()
        )
        if not job:
            return
        now = timezone.now()
        if job.started and job.started > now - timedelta(minutes=4):
            return
        expired = bool(job.started) or job.created < now - timedelta(minutes=5)
        job.started = now
        job.save()
        data = job.case.data()
    result, digest = "unavailable", ""
    try:
        if (
            not expired
            and erp_current()
            and data.get("bank_job") == str(job.token)
            and job.case.scope == job.scope
            and job.case.route != "BLOCKED"
            and not job.case.closed
            and User.objects.filter(
                username=job.actor, is_active=True, groups__name="Accounts Payable"
            ).exists()
        ):
            result, digest = verify_account(
                config["key"], data["payment"]["iban"], data["erp"]["supplier"]
            )
    except (ValueError, TypeError, KeyError, requests.RequestException):
        pass
    with transaction.atomic():
        c = Case.objects.select_for_update().get(pk=job.case_id)
        d = c.data()
        if (
            c.scope == job.scope
            and d.get("bank_job") == str(job.token)
            and not c.closed
        ):
            del d["bank_job"]
            d["bank"] = dict(
                actor=job.actor,
                source=str(job.token),
                provider="BAV v4",
                digest=digest,
                result=result,
                scope=c.scope,
                time=now.isoformat(),
                until=(now + timedelta(hours=24)).timestamp(),
            )
            record(
                c,
                d,
                job.actor,
                "BAV · Bank response" if digest else "BAV · No reliable response",
            )
        BankJob.objects.filter(token=job.token).delete()
    must(bool(digest), "Service unavailable.")


def sync(name):
    config = settings.CONNECTIONS[name]
    state, _ = ConnectionState.objects.get_or_create(name=name)
    try:
        {"mail": mailbox, "erp": orders, "bank": process_bank}[name](config, state)
    except Exception:
        state.healthy = False
    else:
        state.healthy = True
    state.save()
    return state.healthy
