"""Only the current projection for each period survives replacement."""

from django.conf import settings
from django.db import models


class Workspace(models.Model):
    name = models.CharField(max_length=64, unique=True)
    generation = models.PositiveBigIntegerField(default=0)


class Membership(models.Model):
    # The pilot assigns each identity to exactly one business.
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    role = models.CharField(max_length=8, choices=[("owner", "Owner"), ("reviewer", "Reviewer")])


class Revision(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    start = models.DateField()
    end = models.DateField()
    version = models.PositiveBigIntegerField()
    data = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "start", "end"], name="one_current_revision"
            )
        ]
