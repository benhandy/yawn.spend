from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0016_managed")]

    operations = [
        migrations.AlterField("usagesource", "kind", models.CharField(max_length=5)),
        migrations.AddField("usagesource", "publisher_hash", models.CharField(blank=True, max_length=64)),
        migrations.AddField("usagesource", "sequence", models.PositiveBigIntegerField(default=0)),
        migrations.AddField("usagesource", "received", models.DateTimeField(null=True)),
        migrations.AddField("usagesource", "digest", models.CharField(blank=True, max_length=64)),
        migrations.AddField("usagesource", "envelope", models.BinaryField(default=bytes)),
        migrations.AddField("usagesource", "queued", models.BooleanField(default=False)),
    ]
