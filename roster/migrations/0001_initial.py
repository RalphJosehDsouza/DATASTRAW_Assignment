from django.db import migrations, models

WEEKDAYS = list(enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")))
CALENDARS = [("daily", "Every day"), ("holiday_off", "Public holidays off"),
             ("sunday_holiday_off", "Sundays and public holidays off")]


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Pod",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
            ],
        ),
        migrations.CreateModel(
            name="Employee",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("pod", models.ForeignKey("roster.Pod", on_delete=models.PROTECT)),
                ("fixed_off", models.PositiveSmallIntegerField(choices=WEEKDAYS, null=True, blank=True)),
            ],
        ),
        migrations.CreateModel(
            name="Brand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("calendar", models.CharField(max_length=25, choices=CALENDARS, default="daily")),
            ],
        ),
        migrations.CreateModel(
            name="Process",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
            ],
        ),
        migrations.CreateModel(
            name="BrandProcess",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("brand", models.ForeignKey("roster.Brand", on_delete=models.PROTECT)),
                ("process", models.ForeignKey("roster.Process", on_delete=models.PROTECT)),
                ("calendar", models.CharField(max_length=25, choices=CALENDARS, blank=True, default="")),
                ("minimum", models.PositiveSmallIntegerField(default=1)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["brand","process"], name="unique_brand_process"),
            ]},
        ),
        migrations.CreateModel(
            name="Allocation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("employee", models.ForeignKey("roster.Employee", on_delete=models.PROTECT)),
                ("slot", models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)),
                ("role", models.CharField(max_length=10, choices=[("regular", "Regular"), ("relief", "Relief")])),
                ("starts", models.DateField()),
                ("ends", models.DateField(null=True, blank=True)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["employee","slot","starts"], name="unique_allocation_start"),
                models.CheckConstraint(condition=models.Q(ends__isnull=True) | models.Q(ends__gte=models.F("starts")), name="allocation_order"),
            ]},
        ),
        migrations.CreateModel(
            name="WeekdayMinimum",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slot", models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)),
                ("weekday", models.PositiveSmallIntegerField(choices=WEEKDAYS)),
                ("minimum", models.PositiveSmallIntegerField(default=1)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["slot","weekday"], name="unique_weekday_minimum"),
            ]},
        ),
        migrations.CreateModel(
            name="DateMinimum",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slot", models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)),
                ("day", models.DateField()),
                ("minimum", models.PositiveSmallIntegerField(default=1)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["slot","day"], name="unique_date_minimum"),
            ]},
        ),
        migrations.CreateModel(
            name="Holiday",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField(unique=True)),
                ("name", models.CharField(max_length=100)),
            ],
        ),
        migrations.CreateModel(
            name="Absence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("employee", models.ForeignKey("roster.Employee", on_delete=models.PROTECT)),
                ("starts", models.DateField()),
                ("ends", models.DateField()),
                ("kind", models.CharField(max_length=15, choices=[("leave", "Leave"), ("comp_off", "Comp-off"), ("unavailable", "Unavailable")])),
                ("approved", models.BooleanField(default=False)),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(ends__gte=models.F("starts")), name="absence_order"),
            ]},
        ),
        migrations.AddField(model_name="pod", name="lead", field=models.ForeignKey("roster.Employee", on_delete=models.SET_NULL, null=True, blank=True, related_name="led_pods")),
    ]
