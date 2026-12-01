from datetime import date

from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from .dashboard import VIEWS, projection, selection
from .drafts import decode, get_or_generate, live_inputs
from .models import BrandProcess, SavedRoster
from .month_validation import validate_month


def selected_month(raw):
    month = date.fromisoformat(raw + "-01")
    if raw != month.isoformat()[:7]:
        raise ValueError("Use a month in YYYY-MM format.")
    return month


@login_required(login_url="/admin/login/")
@permission_required("roster.view_savedroster", raise_exception=True)
@require_GET
def workspace(request):
    view = request.GET.get("view", "company")
    try:
        month = selected_month(request.GET.get("month", "2027-02"))
        day = date.fromisoformat(request.GET.get("day", month.isoformat()))
        if day.replace(day=1) != month:
            raise ValueError("Choose a day within the selected month.")
        options, selected = selection(view, request.GET.get("entity"))
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc), content_type="text/plain")
    draft = SavedRoster.objects.filter(month=month).first()
    context = {
        "view": view, "views": VIEWS, "entity": selected, "options": options,
        "month": month.isoformat()[:7], "day": day, "draft": draft,
        "may_generate": request.user.has_perm("roster.add_savedroster"),
    }
    if draft:
        inputs, entries = live_inputs(month), decode(draft.duties)
        report = validate_month(inputs, entries)
        slots = BrandProcess.objects.all()
        slot_ids = {(brand, process): pk for brand, process, pk in
                    slots.values_list("brand__name", "process__name", "pk")}
        context.update(projection(inputs, entries, view, selected, day, slots))
        context.update({
            "events": draft.events.select_related("actor").order_by("-pk"),
            "report": report, "dates": inputs.dates,
            "gaps": [(when, brand, process, count, slot_ids[brand, process])
                     for when, brand, process, count in report["shortages"]],
            "duties": sorted(entries[day]),
        })
    return render(request, "roster/workspace.html", context)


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
