from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("roster", "0001_initial")]
    operations = [
        migrations.CreateModel(name="SavedRoster", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("month", models.DateField(unique=True)),
            ("duties", models.JSONField()),
            ("solver_status", models.CharField(max_length=30)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
        ]),
    ]
