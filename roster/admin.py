from django.contrib import admin
from .models import (Absence, Allocation, Brand, BrandProcess, DateMinimum, Employee, Holiday,
                     Pod, Process, WeekdayMinimum)


class AllocationInline(admin.TabularInline):
    model = Allocation
    extra = 0


class WeekdayInline(admin.TabularInline):
    model = WeekdayMinimum
    extra = 0


class DateInline(admin.TabularInline):
    model = DateMinimum
    extra = 0


@admin.register(BrandProcess)
class ProcessAdmin(admin.ModelAdmin):
    list_display = ("brand", "process", "calendar", "minimum")
    list_filter = ("brand", "process")
    inlines = (AllocationInline, WeekdayInline, DateInline)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("name", "pod", "fixed_off")
    list_filter = ("pod",)
    search_fields = ("name",)
    inlines = (AllocationInline,)


admin.site.register([Pod, Brand, Process, Holiday, Absence])
