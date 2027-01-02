"""Keep monthly checks inside the existing protected watch and erasure boundary."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0013_invoice_register")]
    operations = [
        migrations.AddField(model_name="budgetwatch", name="azure_reviews",
                            field=models.JSONField(null=True, editable=False)),
    ]
