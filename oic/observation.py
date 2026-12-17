from collections import Counter
from datetime import timedelta
from statistics import median

from django.db import transaction
from django.utils import timezone

from .access import require
from .domain import Conflict, field, must
from .legacy import canonical
from .models import Assessment, Case, read, seal
from .services import refresh_locked

RESULTS = {
    "correct": "Assessment correct",
    "held": "Unnecessary hold",
    "missed": "Critical discrepancy missed",
    "other": "Other discrepancy",
}


@transaction.atomic
def assess(user, pk, version, raw):
    require(user, "Reviewer")
    case = Case.objects.select_for_update().get(pk=pk)
    refresh_locked(case)
    if (
        str(version) != str(case.version)
        or case.assessments.filter(version=case.version).exists()
    ):
        raise Conflict("Version out of date or already assessed.")
    result = field(raw, "result")
    must(result in RESULTS, "Select an assessment.")
    Assessment.objects.create(
        case=case,
        version=case.version,
        actor=user.username,
        result=result,
        reference=seal({"reference": field(raw, "source", 180), "route": case.route}),
    )


def segment(data):
    erp = data.get("erp")
    if not erp:
        return "Unknown"
    if erp["status"] == "first":
        return "First account"
    if erp["account"] != data["payment"]["iban"]:
        return "Account change"
    if erp["status"] == "paid":
        return "Existing account"
    return "Other"


def report():
    since = timezone.now() - timedelta(days=28)
    rows = {}
    times = {}
    samples = Counter(
        Assessment.objects.filter(created__gte=since).values_list("result", flat=True)
    )
    for case in (
        Case.objects.filter(events__version=1, events__created__gte=since)
        .prefetch_related("events", "assessments")
        .iterator(chunk_size=100)
    ):
        events = list(reversed(case.events.all()))
        first = events[0]
        name = segment(read(first.snapshot)["data"])
        row = rows.setdefault(name, Counter())
        row["cases"] += 1
        data = case.data()
        bank = data.get("bank", {})
        row["missing"] += bank.get("result", "pending") in (
            "pending",
            "unavailable",
        ) or (
            not case.closed
            and bank.get("until", 0) <= timezone.now().timestamp()
            and bank.get("result") != "no_match"
        )
        row["changed"] += case.draft > 1
        row["called"] += any(
            canonical(e.action) in ("Callback confirmed", "Callback discrepancy")
            for e in events
        )
        row["sampled"] += any(a.version == case.version for a in case.assessments.all())
        for event in events:
            if canonical(event.action) == "Draft and bank response reviewed":
                times.setdefault(name, []).append(
                    (event.created - first.created).total_seconds() / 60
                )
                break
    groups = [
        dict(
            name=k,
            n=v["cases"],
            calls=round(100 * v["called"] / v["cases"], 1),
            missing=v["missing"],
            changed=v["changed"],
            sampled=v["sampled"],
            minutes=round(median(times[k]), 1) if k in times else "–",
        )
        for k, v in sorted(rows.items())
    ]
    return dict(
        groups=groups,
        since=since,
        missed=samples["missed"],
        results=[(label, samples[key]) for key, label in RESULTS.items()],
    )
