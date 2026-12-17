import json
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def seal(value):
    return settings.CIPHER.encrypt(
        json.dumps(value, ensure_ascii=False).encode()
    ).decode()


def read(token):
    return json.loads(settings.CIPHER.decrypt(token))


class System(models.Model):
    # A single buyer per installation. Serialize inbox matches and ERP refresh.
    profile = models.CharField(max_length=16)
    buyer = models.CharField(max_length=180)
    heartbeat = models.DateTimeField(null=True)
    parser = models.DateTimeField(null=True)
    last_csv = models.DateTimeField(null=True)
    csv_digest = models.CharField(max_length=64, blank=True)
    owner = models.CharField(max_length=160, blank=True)


class Purchase(models.Model):
    number = models.CharField(max_length=80, primary_key=True)
    payload = models.TextField()
    revision = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)


class Case(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=100)
    supplier = models.CharField(max_length=180)
    order = models.CharField(max_length=80, db_index=True)
    digest = models.CharField(max_length=64, unique=True)
    identity = models.CharField(max_length=64, db_index=True)
    payload = models.TextField()
    version = models.PositiveIntegerField(default=0)
    draft = models.PositiveIntegerField(default=1)
    scope = models.CharField(max_length=64)
    route = models.CharField(max_length=24, db_index=True)
    reasons = models.JSONField(default=list)
    updated = models.DateTimeField(auto_now=True)
    due = models.DateField(null=True)
    expires = models.DateTimeField(null=True)
    owner = models.CharField(max_length=160, blank=True)
    closed = models.BooleanField(default=False)

    def data(self):
        return read(self.payload)


class Event(models.Model):
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="events")
    version = models.PositiveIntegerField()
    actor = models.CharField(max_length=160)
    action = models.CharField(max_length=120)
    snapshot = models.TextField()
    created = models.DateTimeField(default=timezone.now)
    digest = models.CharField(max_length=64)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["case", "version"], name="event_version")
        ]


class Source(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    digest = models.CharField(max_length=64, unique=True)
    original = models.BinaryField()
    document_digest = models.CharField(max_length=64, blank=True)
    label = models.CharField(max_length=160)
    actor = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=30, default="Queued")
    attempts = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=160, blank=True)
    touched = models.DateTimeField(auto_now=True)
    case = models.ForeignKey(
        Case, null=True, on_delete=models.PROTECT, related_name="sources"
    )


class Receipt(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    fingerprint = models.CharField(max_length=64)
    response = models.JSONField()


class Booking(models.Model):
    payment = models.CharField(max_length=64, unique=True, null=True)
    case = models.OneToOneField(Case, on_delete=models.PROTECT)
    reference = models.CharField(max_length=100, unique=True)
    scope = models.CharField(max_length=64)
    actor = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)


class Control(models.Model):
    """External checks are observations. They never bypass application controls."""

    code = models.CharField(max_length=3, db_index=True)
    actor = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)
    expires = models.DateTimeField()
    result = models.CharField(max_length=24)
    evidence = models.TextField()

    class Meta:
        ordering = ["-created", "-pk"]


class Reservation(models.Model):
    """Shadow ERP reservation. No file generation or payment authorization."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(Case, on_delete=models.PROTECT)
    identity = models.CharField(max_length=64)
    scope = models.CharField(max_length=64)
    payment = models.CharField(max_length=64)
    active = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["identity"],
                condition=models.Q(active=True),
                name="one_reservation_per_claim",
            ),
            models.UniqueConstraint(
                fields=["payment"],
                condition=models.Q(active=True),
                name="one_reservation_per_payment",
            ),
        ]


class ConnectionState(models.Model):
    name = models.CharField(max_length=32, primary_key=True)
    updated = models.DateTimeField(auto_now=True)
    healthy = models.BooleanField(default=False)
    cursor = models.JSONField(default=dict)


class Envelope(models.Model):
    identifier = models.UUIDField(primary_key=True)
    core = models.CharField(max_length=64)
    document = models.CharField(max_length=64)


class BankJob(models.Model):
    case = models.OneToOneField(Case, on_delete=models.PROTECT)
    actor = models.CharField(max_length=160)
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    scope = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True)
    started = models.DateTimeField(null=True)


class Assessment(models.Model):
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="assessments")
    version = models.PositiveIntegerField()
    result = models.CharField(max_length=32)
    reference = models.TextField()
    actor = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["case", "version"], name="one_sample_per_version"
            )
        ]
