from importlib import import_module

import django.db.models.deletion
from django.db import migrations, models


isolate = import_module("enterprise.migrations.0010_budget_watch").isolate


class Migration(migrations.Migration):

    dependencies = [
        ('enterprise', '0021_brief_issue'),
    ]

    operations = [
        migrations.CreateModel(
            name='CloseEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('provider', models.CharField(max_length=12)),
                ('month', models.DateField()),
                ('actor', models.PositiveBigIntegerField()),
                ('kind', models.CharField(max_length=16)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('review', models.PositiveBigIntegerField()),
                ('issue', models.PositiveBigIntegerField(null=True)),
                ('detail', models.JSONField()),
                ('watch', models.ForeignKey(db_column='workspace_id', on_delete=django.db.models.deletion.CASCADE, to='enterprise.budgetwatch')),
            ],
        ),
        isolate("enterprise_closeevent"),
    ]
