"""Translate presentation labels without changing API or audit values."""

import re

from django import template
from django.utils.translation import gettext

from oic.legacy import canonical

register = template.Library()
STATUS = {
    "pending": "Open",
    "booked": "Booked",
    "rejected": "Rejected",
    "paid": "Paid",
    "first": "First account",
    "contract": "Contract",
    "revoked": "Revoked",
    "cancelled": "Cancelled",
}
PATTERNS = (
    (r"Row (?P<line>\d+) · (?P<reason>.+)", "Row %(line)s · %(reason)s"),
    (
        r"Field (?P<key>\w+) is missing or invalid\.",
        "Field %(key)s is missing or invalid.",
    ),
    (r"(?P<count>\d+) orders updated\.", "%(count)s orders updated."),
    (
        r"(?P<count>\d+) journal entries reconciled\.",
        "%(count)s journal entries reconciled.",
    ),
    (
        r"(?P<code>B\d\d) recorded\. This note does not replace a technical test\.",
        "%(code)s recorded. This note does not replace a technical test.",
    ),
)


@register.filter
def ui(value):
    label = canonical(str(value))
    for pattern, message in PATTERNS:
        if match := re.fullmatch(pattern, label):
            parts = match.groupdict()
            if "reason" in parts:
                parts["reason"] = ui(parts["reason"])
            return gettext(message) % parts
    return gettext(STATUS.get(label, label)) if label else ""
