"""A database lineage survives logical dumps. Runtime can only read it."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0003_importjob")]
    operations = [migrations.RunSQL("""
        CREATE TABLE enterprise_recovery_root (
            singleton boolean PRIMARY KEY CHECK (singleton),
            lineage uuid NOT NULL DEFAULT gen_random_uuid()
        );
        INSERT INTO enterprise_recovery_root(singleton) VALUES (true);
    """, "DROP TABLE enterprise_recovery_root")]
