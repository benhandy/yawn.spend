"""Issued monthly briefs live and expire with the workspace's evidence."""
from django.db import models


class BriefIssue(models.Model):
    watch = models.ForeignKey("BudgetWatch", on_delete=models.CASCADE, db_column="workspace_id")
    provider = models.CharField(max_length=12)
    month = models.DateField()
    number = models.PositiveIntegerField()
    issued = models.DateTimeField()
    issuer = models.PositiveBigIntegerField()
    # References are immutable coordinates in this workspace. Erasure is by watch,
    # never by member, revision or preceding edition.
    review = models.PositiveBigIntegerField()
    basis = models.PositiveBigIntegerField(null=True)
    previous = models.PositiveBigIntegerField(null=True)
    inputs = models.JSONField()
    document = models.TextField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=("watch", "provider", "month", "number"),
                                              name="brief_edition")]

    @property
    def identifier(self):
        return f"YS-{self.watch_id}-{self.provider.replace(' ', '-')}-{self.month:%Y%m}-{self.number:03}-R{self.review}"

    @property
    def url(self):
        return f"/budget/full/issues/{self.pk}/"
