from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0001_initial")]
    operations = [migrations.RunSQL("""
        ALTER TABLE enterprise_revision ENABLE ROW LEVEL SECURITY;
        ALTER TABLE enterprise_revision FORCE ROW LEVEL SECURITY;
        CREATE POLICY selected_business ON enterprise_revision
        USING (workspace_id = nullif(current_setting('spend.business', true), '')::bigint
            AND EXISTS (SELECT 1 FROM enterprise_membership m
                WHERE m.workspace_id = enterprise_revision.workspace_id
                AND m.user_id = nullif(current_setting('spend.actor', true), '')::bigint));
    """, """
        DROP POLICY selected_business ON enterprise_revision;
        ALTER TABLE enterprise_revision NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE enterprise_revision DISABLE ROW LEVEL SECURITY;
    """)]
