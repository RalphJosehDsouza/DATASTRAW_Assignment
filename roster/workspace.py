from datetime import date
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST
from .drafts import decode, get_or_generate, live_inputs
from .models import BrandProcess, SavedRoster
from .month_validation import validate_month


def selected_month(raw):
    return date.fromisoformat(raw + "-01")


@login_required(login_url="/admin/login/")
@permission_required("roster.view_savedroster", raise_exception=True)
@require_GET
def workspace(request):
    try:
        month = selected_month(request.GET.get("month", "2027-02"))
    except ValueError:
        return HttpResponseBadRequest("Use a month in YYYY-MM format.")
    draft = SavedRoster.objects.filter(month=month).first()
    report = None
    gaps = []
    if draft:
        report = validate_month(live_inputs(month), decode(draft.duties))
        slot_ids = {(brand, process): pk for brand, process, pk in
                    BrandProcess.objects.values_list("brand__name", "process__name", "pk")}
        gaps = [(day, brand, process, count, slot_ids[brand, process])
                for day, brand, process, count in report["shortages"]]
    return render(request, "roster/workspace.html", {
        "events": draft.events.select_related("actor").order_by("-pk") if draft else (),
        "month": month.strftime("%Y-%m"), "draft":draft, "gaps": gaps,
        "daily_rows": sorted(draft.duties.items()) if draft else [], "report":report, "may_generate":request.user.has_perm("roster.add_savedroster")})


@login_required(login_url="/admin/login/")
@permission_required(["roster.add_savedroster", "roster.view_savedroster"], raise_exception=True)
@require_POST
def generate(request):
    try:
        month = selected_month(request.POST.get("month", ""))
        get_or_generate(month)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    return redirect("/?month=" + month.strftime("%Y-%m"))
