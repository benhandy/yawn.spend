"""Short-lived shared resource accounting. No applicant or workspace identifiers."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0008_agent_plan")]
    operations = [
        migrations.RunSQL("""
            CREATE TABLE enterprise_admission (
                lane text NOT NULL CHECK (lane IN ('identity', 'preview')),
                at_time timestamptz NOT NULL DEFAULT clock_timestamp(),
                units integer NOT NULL CHECK (units > 0)
            );
            CREATE INDEX admission_window ON enterprise_admission(lane, at_time);
        """, "DROP TABLE enterprise_admission;"),
    ]
