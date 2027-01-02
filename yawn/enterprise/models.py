"""Separate business membership, current evidence and minimal activity trail."""
import uuid

from django.conf import settings
from django.db import models


class Workspace(models.Model):
    name = models.CharField(max_length=64)
    generation = models.PositiveBigIntegerField(default=0)
    review_days = models.PositiveSmallIntegerField(default=0)
    review_due = models.DateField(null=True)
    pilot = models.JSONField(default=dict)


class Membership(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    role = models.CharField(max_length=8, choices=[("owner", "Owner"), ("reviewer", "Reviewer")])
    can_export = models.BooleanField(default=True)
    directory_id = models.UUIDField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["workspace", "user"], name="one_seat"),
            models.UniqueConstraint(fields=["workspace", "directory_id"], name="one_directory_id"),
            models.UniqueConstraint(fields=["workspace"], condition=models.Q(role="owner"), name="one_owner"),
        ]


class Revision(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    start = models.DateField()
    end = models.DateField()
    version = models.PositiveBigIntegerField()
    data = models.JSONField()
    followup = models.JSONField(default=dict)
    close_check = models.JSONField(null=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "start", "end"], name="one_current_revision"
            )
        ]


class Invitation(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    email = models.EmailField()
    token = models.CharField(max_length=64, unique=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "email"], name="one_invite")]


class Audit(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=64)
    actor_seat = models.PositiveBigIntegerField(null=True)
    subject_seat = models.PositiveBigIntegerField(null=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "-created", "-id"], name="workspace_activity_recent")]


class ImportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    # Recheck both identifiers. Rejoining must not revive a previous membership.
    seat_id = models.PositiveBigIntegerField()
    actor_id = models.PositiveBigIntegerField()
    generation = models.PositiveBigIntegerField()
    created = models.DateTimeField(auto_now_add=True)
    extension = models.CharField(max_length=4)
    state = models.CharField(max_length=10, default="queued")
    attempts = models.PositiveSmallIntegerField(default=0)
    lease = models.DateTimeField(null=True)
    message = models.TextField(blank=True)
    payload = models.BinaryField()
    revision_id = models.PositiveBigIntegerField(null=True)
    # The earlier attempt can expire independently. Always resolve under the active seat.
    source_job = models.UUIDField(null=True)
    source_choice = models.CharField(max_length=8, null=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "created"], name="job_history")]


class AgentPlan(models.Model):
    """The single current simulation, independent of uploaded billing periods."""
    workspace = models.OneToOneField(Workspace, primary_key=True, on_delete=models.CASCADE)
    inputs = models.JSONField()
    growth = models.SmallIntegerField()
    example = models.BooleanField(default=False)
    updated = models.DateTimeField(auto_now=True)


class BudgetWatch(models.Model):
    """Due cursor for the one active budget. History survives a cycle change."""
    workspace = models.OneToOneField(Workspace, primary_key=True, on_delete=models.CASCADE)
    invoices = models.JSONField(null=True, editable=False)
    azure_reviews = models.JSONField(null=True, editable=False)
    due = models.DateTimeField(null=True)
    checked = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)


class BudgetEvent(models.Model):
    """Immutable evidence, evaluation and local notice for a material transition."""
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    at = models.DateTimeField()
    action = models.CharField(max_length=16)
    snapshot = models.JSONField()

    class Meta:
        indexes = [models.Index(fields=["workspace", "-id"], name="budget_history")]


class UsageSource(models.Model):
    """One approved source for the current cycle, retired on disconnect."""
    workspace = models.OneToOneField(Workspace, primary_key=True, on_delete=models.CASCADE)
    identity = models.UUIDField(default=uuid.uuid4, unique=True)
    seat_id = models.PositiveBigIntegerField()
    scope = models.JSONField()
    kind = models.CharField(max_length=5)
    automatic = models.BooleanField(default=False)
    paused = models.BooleanField(default=False)
    version = models.PositiveBigIntegerField()
    due = models.DateTimeField(null=True)
    checked = models.DateTimeField(null=True)
    success = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    cursor = models.CharField(max_length=10, blank=True)
    pending = models.JSONField(default=list)
    history = models.JSONField(default=list)
    sequence = models.PositiveBigIntegerField(default=0)
    received = models.DateTimeField(null=True)
    digest = models.CharField(max_length=64, blank=True)
    queued = models.BooleanField(default=False)


class CostReview(models.Model):
    """Submitted evidence only. The watch owns erasure, independent of its active cycle."""
    watch = models.ForeignKey(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE)
    provider = models.CharField(max_length=12)
    month = models.DateField()
    revision = models.PositiveIntegerField()
    summary = models.JSONField()
    pages = models.JSONField()
    invoice = models.JSONField(null=True)
    saved = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["watch", "provider", "month", "revision"], name="cost_review_revision")
        ]


class ManagedIdentity(models.Model):
    """Immutable login binding. A verified address alone never links an existing account."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    issuer = models.CharField(max_length=255)
    subject = models.CharField(max_length=255)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["issuer", "subject"], name="one_identity")]


class DeliveryBox(models.Model):
    """One recipient and one pending exception per monitored business."""
    watch = models.OneToOneField(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE, primary_key=True)
    seat_id = models.PositiveBigIntegerField()
    enabled = models.BooleanField(default=False)
    pending = models.PositiveBigIntegerField(null=True)
    due = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    history = models.JSONField(default=list)
    version = models.UUIDField(default=uuid.uuid4)


class InboxObject(models.Model):
    """The proposal, encrypted object and capability verifier are owner-only."""
    source = models.OneToOneField(UsageSource, db_column="workspace_id", primary_key=True,
                                  related_name="payload", on_delete=models.CASCADE)
    publisher_hash = models.CharField(max_length=64, blank=True)
    envelope = models.BinaryField(default=bytes)
    pending = models.JSONField(default=list)


class ReviewCase(models.Model):
    """One monthly question per finding. Seat IDs cannot follow a re-invitation."""
    watch = models.ForeignKey(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE)
    provider = models.CharField(max_length=12)
    month = models.DateField()
    topic = models.CharField(max_length=16)
    source = models.ForeignKey(CostReview, on_delete=models.CASCADE)
    basis = models.JSONField()
    question = models.CharField(max_length=500)
    assignee = models.PositiveBigIntegerField()
    due = models.DateField()
    respond = models.BooleanField(default=False)
    status = models.CharField(max_length=16)
    turn = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["watch", "provider", "month", "topic"], name="one_review_case")
        ]


class CaseEvent(models.Model):
    """Owner action or revision. History is erased with the source, never reassigned."""
    watch = models.ForeignKey(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE)
    case = models.ForeignKey(ReviewCase, on_delete=models.CASCADE, related_name="events")
    actor = models.PositiveBigIntegerField()
    action = models.CharField(max_length=32)
    note = models.CharField(max_length=600)
    basis = models.JSONField()
    turn = models.PositiveIntegerField()
    created = models.DateTimeField(auto_now_add=True)


class CaseResponse(models.Model):
    """A scoped response is a separate insert and cannot edit the case or charges."""
    watch = models.ForeignKey(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE)
    case = models.ForeignKey(ReviewCase, on_delete=models.CASCADE, related_name="responses")
    actor = models.PositiveBigIntegerField()
    turn = models.PositiveIntegerField()
    finding = models.CharField(max_length=16)
    note = models.CharField(max_length=600)
    basis = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["case", "turn"], condition=~models.Q(finding="comment"),
                                    name="one_conclusion_per_request")
        ]


from .issue_model import BriefIssue  # noqa: E402,F401


class CloseEvent(models.Model):
    """Append-only owner decisions. History follows the billing evidence on erasure."""
    watch = models.ForeignKey(BudgetWatch, db_column="workspace_id", on_delete=models.CASCADE)
    provider = models.CharField(max_length=12)
    month = models.DateField()
    actor = models.PositiveBigIntegerField()
    kind = models.CharField(max_length=16)
    created = models.DateTimeField(auto_now_add=True)
    review = models.PositiveBigIntegerField()
    issue = models.PositiveBigIntegerField(null=True)
    detail = models.JSONField()


from .directory_model import DirectoryWatermark  # noqa: E402,F401
