from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class RestPolicy(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    leave_counts = models.BooleanField("Approved leave counts toward weekly rest", default=True,
        help_text="Includes comp-off. Each Monday–Sunday week requires one rest day. "
                  "The maximum work streak is six days.")

    class Meta:
        verbose_name = "organization rest policy"
        verbose_name_plural = "organization rest policy"
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="single_rest_policy")]

    def __str__(self):
        return "Organization weekly rest"


class SavedRoster(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        WITH_GAPS = "published_with_gaps", "Published with gaps"

    month = models.DateField(unique=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    duties = models.JSONField()
    solver_status = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)


class RosterEvent(models.Model):
    roster = models.ForeignKey(SavedRoster, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    state = models.CharField(max_length=24, choices=SavedRoster.Status.choices)
    gaps = models.JSONField(default=list)

WEEKDAYS = list(enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")))
CALENDARS = [("daily", "Every day"), ("holiday_off", "Public holidays off"),
             ("sunday_holiday_off", "Sundays and public holidays off")]


class Pod(models.Model):
    name = models.CharField(max_length=100, unique=True)
    lead = models.ForeignKey("roster.Employee", on_delete=models.SET_NULL, null=True, blank=True, related_name="led_pods")

    def clean(self):
        if self.lead_id and self.lead.pod_id != self.pk:
            raise ValidationError({"lead": "Choose an employee in this pod."})

    def __str__(self):
        return self.name


class Employee(models.Model):
    name = models.CharField(max_length=100, unique=True)
    pod = models.ForeignKey("roster.Pod", on_delete=models.PROTECT)
    fixed_off = models.PositiveSmallIntegerField(choices=WEEKDAYS, null=True, blank=True)
    preferred_off = models.PositiveSmallIntegerField(
        "Preferred weekday off", choices=WEEKDAYS, null=True, blank=True,
        help_text="The scheduler tries to keep this day free when coverage permits.",
    )

    def clean(self):
        if self.pk and self.led_pods.exclude(pk=self.pod_id).exists():
            raise ValidationError({"pod": "Reassign the pod lead before moving this employee."})

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True)
    calendar = models.CharField(max_length=25, choices=CALENDARS, default="daily")

    def __str__(self):
        return self.name


class Process(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class BrandProcess(models.Model):
    brand = models.ForeignKey("roster.Brand", on_delete=models.PROTECT)
    process = models.ForeignKey("roster.Process", on_delete=models.PROTECT)
    calendar = models.CharField(max_length=25, choices=CALENDARS, blank=True, default="")
    minimum = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["brand","process"], name="unique_brand_process"),
        ]

    def __str__(self):
        return f"{self.brand} / {self.process}"


class Allocation(models.Model):
    employee = models.ForeignKey("roster.Employee", on_delete=models.PROTECT)
    slot = models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)
    role = models.CharField(max_length=10, choices=[("regular", "Regular"), ("relief", "Relief")])
    starts = models.DateField()
    ends = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["employee","slot","starts"], name="unique_allocation_start"),
            models.CheckConstraint(condition=models.Q(ends__isnull=True) | models.Q(ends__gte=models.F("starts")), name="allocation_order"),
        ]


class WeekdayMinimum(models.Model):
    slot = models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    minimum = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["slot","weekday"], name="unique_weekday_minimum"),
        ]


class DateMinimum(models.Model):
    slot = models.ForeignKey("roster.BrandProcess", on_delete=models.PROTECT)
    day = models.DateField()
    minimum = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["slot","day"], name="unique_date_minimum"),
        ]


class Holiday(models.Model):
    day = models.DateField(unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Absence(models.Model):
    employee = models.ForeignKey("roster.Employee", on_delete=models.PROTECT)
    starts = models.DateField()
    ends = models.DateField()
    kind = models.CharField(max_length=15, choices=[("leave", "Leave"), ("comp_off", "Comp-off"), ("unavailable", "Unavailable")])
    approved = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(ends__gte=models.F("starts")), name="absence_order"),
        ]

    def __str__(self):
        return f"{self.employee}: {self.starts} to {self.ends}"
