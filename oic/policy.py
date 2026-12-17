"""Pure routing rules for typed local evidence. No bank or payment integration."""
from dataclasses import dataclass, fields
from enum import Enum


class Check(Enum):
    PASS = 'pass'
    UNKNOWN = 'unknown'
    CONFLICT = 'conflict'


class Account(Enum):
    UNKNOWN = 'unknown'
    FIRST = 'first'
    ESTABLISHED = 'approved_and_paid'
    CHANGED = 'new_for_existing_supplier'
    REVOKED = 'revoked'


class Bank(Enum):
    MATCH = 'match'
    CLOSE = 'close'
    NO_MATCH = 'no_match'
    UNAVAILABLE = 'unavailable'
    PENDING = 'pending'


class ITP(Enum):
    ABSENT = 'absent'
    INCOMPLETE = 'incomplete'
    INVALID = 'invalid'
    RECENT = 'recently_bound'
    VERIFIED = 'verified'


class Route(Enum):
    STOP = 'BLOCKED'
    REVIEW = 'CLARIFY'
    FIRST = 'SECOND_REVIEW'
    NORMAL = 'STANDARD'


@dataclass(frozen=True)
class Facts:
    # Adapters supply findings checked against independent sources.
    supplier: Check = Check.UNKNOWN      # Independently identified legal entity
    business: Check = Check.UNKNOWN      # Order, buyer, amount and delivery
    consistency: Check = Check.UNKNOWN   # Original, document views, account and draft
    unique: Check = Check.UNKNOWN        # Duplicates, open items and paid invoices
    channel: Check = Check.UNKNOWN       # Agreed delivery channel
    direct: Check = Check.UNKNOWN        # Supplier is the direct payee
    account: Account = Account.UNKNOWN   # Approved master data only
    bank: Bank = Bank.PENDING            # Current result for the expected payee
    itp: ITP = ITP.ABSENT
    require_itp: bool = False
    contract_account: bool = False       # Exact IBAN in an independent contract
    callback: bool = False               # Independent callback tied to this draft
    attested_account: bool = False       # Current attestation for the payee PID and IBAN


@dataclass(frozen=True)
class Decision:
    route: Route
    reasons: tuple[str, ...]


def evaluate(f: Facts) -> Decision:
    if type(f) is not Facts or any(type(getattr(f, c.name)) is not c.type for c in fields(Facts)):
        raise TypeError('Only typed internal findings are allowed')
    stops, review = [], []
    for field in ('supplier', 'business', 'consistency', 'unique', 'direct'):
        value = getattr(f, field)
        if value is Check.CONFLICT:
            stops.append(field.upper() + '_CONFLICT')
        elif value is Check.UNKNOWN:
            review.append(field.upper() + '_OPEN')
    if f.account is Account.REVOKED:
        stops.append('ACCOUNT_REVOKED')
    if f.account is Account.UNKNOWN:
        review.append('ACCOUNT_HISTORY_UNKNOWN')
    if f.bank is Bank.NO_MATCH:
        stops.append('BANK_NO_MATCH')
    elif f.bank is not Bank.MATCH:
        review.append('BANK_' + f.bank.name)
    if f.itp is ITP.INVALID:
        stops.append('INVALID_ITP')
    elif f.require_itp and f.itp is ITP.ABSENT:
        stops.append('REQUIRED_ITP_MISSING')
    elif f.itp in (ITP.RECENT, ITP.INCOMPLETE):
        review.append('ITP_' + f.itp.name)
    if f.attested_account and f.itp is ITP.ABSENT:
        stops.append('INCONSISTENT_INPUT')
    if f.channel is Check.CONFLICT:
        stops.append('CHANNEL_CONFLICT')
    elif f.channel is Check.UNKNOWN and f.itp is not ITP.VERIFIED and not f.callback:
        review.append('CHANNEL_UNCONFIRMED')
    if f.account is Account.CHANGED and not f.callback:
        review.append('CHANGE_CALLBACK_REQUIRED')
    if f.account is Account.FIRST and not (
        f.contract_account or f.callback or (f.itp is ITP.VERIFIED and f.attested_account)
    ):
        review.append('FIRST_ACCOUNT_UNCONFIRMED')
    if stops:
        return Decision(Route.STOP, tuple(stops + review))
    if review:
        return Decision(Route.REVIEW, tuple(review))
    if f.account in (Account.FIRST, Account.CHANGED):
        return Decision(Route.FIRST, (f.account.name + '_ACCOUNT',))
    return Decision(Route.NORMAL, ('APPROVED_ACCOUNT',))


if __name__ == '__main__':
    from dataclasses import replace
    initial = Facts(supplier=Check.PASS, business=Check.PASS, consistency=Check.PASS,
                    unique=Check.PASS, channel=Check.PASS, direct=Check.PASS,
                    bank=Bank.MATCH, account=Account.FIRST)
    for name, changes in [
        ('Only the name matches the new IBAN', {}),
        ('IBAN appears in a confirmed contract', dict(contract_account=True)),
        ('Callback recorded for this invoice', dict(callback=True)),
        ('Signed without account evidence', dict(itp=ITP.VERIFIED)),
        ('ITP with account evidence', dict(itp=ITP.VERIFIED, attested_account=True)),
        ('Previously approved and paid account', dict(account=Account.ESTABLISHED)),
        ('New IBAN despite a matching name', dict(account=Account.CHANGED)),
        ('Expected signature missing', dict(require_itp=True, account=Account.ESTABLISHED)),
    ]:
        decision = evaluate(replace(initial, **changes))
        print(f'{name:<49} {decision.route.value:<15}', ', '.join(decision.reasons))
