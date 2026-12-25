"""Keep monthly checks inside the existing protected watch and erasure boundary."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0012_revision_close_check")]
    operations = [
        migrations.AddField(model_name="budgetwatch", name="invoices",
                            field=models.JSONField(null=True, editable=False)),
    ]
