from django.contrib import admin
from .models import (Absence, Allocation, Brand, BrandProcess, DateMinimum, Employee, Holiday,
                     Pod, Process, RestPolicy, WeekdayMinimum)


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
    list_display = ("name", "pod", "fixed_off", "preferred_off")
    list_filter = ("pod",)
    search_fields = ("name",)
    inlines = (AllocationInline,)


@admin.register(RestPolicy)
class RestPolicyAdmin(admin.ModelAdmin):
    list_display = ("__str__", "leave_counts")

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not RestPolicy.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Pod, Brand, Process, Holiday, Absence])
