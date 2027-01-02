"""Keep directory deprovisioning decisions after their reviewer seat disappears."""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("enterprise", "0022_close_event")]
    operations = [
        migrations.AddField(
            model_name="audit", name="actor_seat", field=models.PositiveBigIntegerField(null=True),
        ),
        migrations.AddField(
            model_name="audit", name="subject_seat", field=models.PositiveBigIntegerField(null=True),
        ),
        migrations.CreateModel(
            name="DirectoryWatermark",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("external", models.UUIDField()),
                ("revision", models.PositiveBigIntegerField()),
                ("active", models.BooleanField()),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="enterprise.workspace")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("workspace", "external"), name="one_directory_resource"),
                models.UniqueConstraint(fields=("workspace", "user"), name="one_directory_subject"),
            ]},
        ),
        migrations.RunSQL("""
            ALTER TABLE enterprise_directorywatermark ENABLE ROW LEVEL SECURITY;
            ALTER TABLE enterprise_directorywatermark FORCE ROW LEVEL SECURITY;
            CREATE POLICY owner_directory ON enterprise_directorywatermark FOR ALL USING (
                workspace_id = nullif(current_setting('spend.business', true), '')::bigint
                AND EXISTS (SELECT 1 FROM enterprise_membership m JOIN auth_user u ON u.id=m.user_id
                    WHERE m.workspace_id = enterprise_directorywatermark.workspace_id AND u.is_active
                    AND m.user_id = nullif(current_setting('spend.actor', true), '')::bigint
                    AND m.role = 'owner'));
        """, "DROP POLICY owner_directory ON enterprise_directorywatermark"),
    ]
