"""Local directory resource ordering. Provider identifiers never enter the audit text."""
from django.conf import settings
from django.db import models


class DirectoryWatermark(models.Model):
    workspace = models.ForeignKey("Workspace", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    external = models.UUIDField()
    revision = models.PositiveBigIntegerField()
    active = models.BooleanField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("workspace", "external"), name="one_directory_resource"),
            models.UniqueConstraint(fields=("workspace", "user"), name="one_directory_subject"),
        ]
