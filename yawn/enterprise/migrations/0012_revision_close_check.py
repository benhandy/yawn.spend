"""Inherit the statement's forced tenant policy, replacement and erasure lifecycle."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0011_usage_source")]
    operations = [
        migrations.AddField(model_name="revision", name="close_check",
                            field=models.JSONField(null=True, editable=False)),
    ]
