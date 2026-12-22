"""Separate business membership, current evidence and minimal activity trail."""

from django.conf import settings
from django.db import models


class Workspace(models.Model):
    name = models.CharField(max_length=64)
    generation = models.PositiveBigIntegerField(default=0)


class Membership(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    role = models.CharField(max_length=8, choices=[("owner", "Owner"), ("reviewer", "Reviewer")])


    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["workspace", "user"], name="one_seat"),
            models.UniqueConstraint(fields=["workspace"], condition=models.Q(role="owner"), name="one_owner"),
        ]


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
    created = models.DateTimeField(auto_now_add=True)
