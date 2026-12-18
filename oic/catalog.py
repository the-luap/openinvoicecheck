from .policy import Route
from .services import FIELDS

ROUTES = {
    Route.STOP.value: "Blocked",
    Route.REVIEW.value: "Needs clarification",
    Route.FIRST.value: "Second review",
    Route.NORMAL.value: "Standard process",
}
REASONS = {
    "FORMAL_OPEN": (
        "Check the document validation result",
        "F06",
    ),
    "BUYER_CONFLICT": ("Invoice belongs to a different buyer", "F01"),
    "SUPPLIER_OPEN": ("Supplier not yet confirmed", "F02"),
    "SUPPLIER_CONFLICT": ("Supplier differs from the order", "F02"),
    "BUSINESS_OPEN": ("Order or delivery confirmation missing", "F01"),
    "BUSINESS_CONFLICT": ("Amount due differs", "F01"),
    "CONSISTENCY_OPEN": ("Visual document check pending", "F06"),
    "CONSISTENCY_CONFLICT": ("Conflicting document, draft or evidence", "F09"),
    "UNIQUE_OPEN": ("Check open item", "F08"),
    "UNIQUE_CONFLICT": ("Same invoice number with different content", "F08"),
    "CHANNEL_OPEN": ("Delivery channel pending", "F03"),
    "CHANNEL_UNCONFIRMED": ("Delivery channel unconfirmed", "F03"),
    "CHANNEL_CONFLICT": ("Delivery channel inconsistent", "F03"),
    "DIRECT_CONFLICT": ("Payee differs from supplier", "F09"),
    "DIRECT_OPEN": ("Payee unclear", "F02"),
    "ACCOUNT_HISTORY_UNKNOWN": ("Account history missing", "F10"),
    "ACCOUNT_REVOKED": ("Revoked account", "F10"),
    "FIRST_ACCOUNT_UNCONFIRMED": (
        "Confirm the supplier’s first account",
        "F04",
    ),
    "CHANGE_CALLBACK_REQUIRED": ("New IBAN requires a callback", "F04"),
    "BANK_NO_MATCH": ("Payee and IBAN do not match", "F09"),
    "BANK_UNAVAILABLE": ("Bank could not complete the check", "F05"),
    "BANK_PENDING": ("Waiting for bank response", "F05"),
    "BANK_CLOSE": ("Partial payee name match", "F05"),
    "FIRST_ACCOUNT": ("Verify the first account against the draft", "F07"),
    "CHANGED_ACCOUNT": ("The supplier changed accounts", "F07"),
    "APPROVED_ACCOUNT": ("Known account matches", "F07"),
    "INVALID_ITP": ("Invalid ITP evidence", "F09"),
    "REQUIRED_ITP_MISSING": ("Required ITP evidence missing", "B08"),
    "ITP_INCOMPLETE": ("Incomplete ITP evidence", "B08"),
    "ITP_RECENT": ("Signing key too new", "B08"),
    "INCONSISTENT_INPUT": ("Conflicting ITP details", "B08"),
}
LABELS = dict(
    iban="Full IBAN",
    payee="Account holder",
    amount="Amount due in EUR",
    order="Order",
    number="Invoice number",
    position="Contact role",
    source="Source reference",
    currency="Currency",
    reference="Payment reference",
    payment_id="Payment ID",
    due="Due date",
    supplier="Supplier",
    buyer="Buyer",
    reminder="Reminder (optional)",
    result="Result",
    status="Journal status",
)
BANK = {
    "pending": "Awaiting response",
    "match": "Match",
    "close": "Close match",
    "no_match": "No match",
    "unavailable": "Check unavailable",
}
COMPARE = {"same": "All details match", "different": "Report discrepancy"}
JOURNAL = {
    "pending": "Open",
    "rejected": "Rejected",
    "booked": "Booked",
    "cancelled": "Cancelled",
}
ACTIONS = {
    "sight": (
        "Compare document",
        "F06",
        "Compare the original with the imported fields. Leave the case open if you cannot read a value.",
    ),
    "channel": (
        "Check delivery channel",
        "F03",
        "Check the sender and delivery method against the original agreement.",
    ),
    "callback": (
        "Record callback",
        "F04",
        "Enter the answers as you hear them. Do not read out the IBAN.",
    ),
    "bank": (
        "Record bank response",
        "F05",
        "Only check the bank portal when you intend to pay. Use the expected name from the order.",
    ),
    "review": (
        "Perform second review",
        "F07",
        "Check the full draft and bank response yourself. This will not initiate a payment.",
    ),
    "payment": (
        "Edit draft",
        "F07",
        "Changes invalidate previous bank checks, callbacks and reviews.",
    ),
    "reconcile": (
        "Reconcile journal",
        "F08",
        "Look up the status in the ERP or bank journal. Use the unique journal ID as the source reference.",
    ),
    "assign": (
        "Take ownership",
        "F01",
        "Your name will appear as the owner. Add a reminder if you need to follow up.",
    ),
    "report": (
        "Report discrepancy",
        "F09",
        "This blocks the case in OpenInvoCheck. Put the payment on hold in the ERP as well.",
    ),
    "manual": (
        "Enter PDF details",
        "F06",
        "Enter supported individual invoices only. Copy all values from the protected original.",
    ),
}
FIELDS_MANUAL = {
    "supplier",
    "buyer",
    "number",
    "order",
    "amount",
    "iban",
    "payee",
    "currency",
    "due",
}


def fields(action, values=None):
    values = values or {}
    for key, label in LABELS.items():
        if key not in (FIELDS_MANUAL if action == "manual" else FIELDS[action]):
            continue
        options = (
            (BANK if action == "bank" else COMPARE)
            if key == "result"
            else JOURNAL
            if key == "status"
            else {}
        )
        if action == "callback" and key == "source":
            label = "Procurement contact reference"
        yield dict(
            key=key,
            label=label,
            value=values.get(key, ""),
            choices=options.items() if options else None,
            kind="date" if key in ("reminder", "due") else "text",
        )


def describe(c):
    c.title = ROUTES[c.route]
    c.explanations = [REASONS[k] for k in c.reasons]
    c.reason, c.help_id = c.explanations[0]
    return c
