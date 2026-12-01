from datetime import date, timedelta
from hashlib import sha256
import json

from django.contrib.auth.decorators import permission_required
from django.core import signing
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .coverage import Slot
from .drafts import decode, encode, live_inputs
from .models import BrandProcess, SavedRoster
from .repairs import candidates, day_report, preview


CHANGE = ("roster.view_savedroster", "roster.change_savedroster")
PREVIEW_SALT = "roster.edit.preview"


def following_work(last_day):
    following = SavedRoster.objects.filter(month=last_day + timedelta(days=1)).first()
    if following is None:
        return {}
    return {day: {d.employee for d in duties} for day, duties in decode(following.duties).items()
            if day <= last_day + timedelta(days=6)}


@require_GET
@permission_required("roster.view_savedroster", raise_exception=True)
def gap_candidates(request, pk, gap_id):
    roster = get_object_or_404(SavedRoster, pk=pk)
    slot_record = get_object_or_404(BrandProcess.objects.select_related("brand", "process"), pk=gap_id)
    slot = Slot(slot_record.brand.name, slot_record.process.name)
    try:
        day = date.fromisoformat(request.GET.get("day", ""))
        inputs, entries = live_inputs(roster.month), decode(roster.duties)
        choices, excluded = candidates(inputs, entries, day, slot, following_work(inputs.dates[-1]))
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    current = day_report(inputs, entries, day)
    return render(request, "roster/candidates.html", {
        "roster": roster, "day": day.isoformat(), "slot": slot,
        "choices": choices, "excluded": excluded, "counts": current.coverage[slot],
        "may_edit": roster.status == SavedRoster.Status.DRAFT and request.user.has_perms(CHANGE),
    })


def project(roster, params):
    day = date.fromisoformat(params["day"])
    entries = decode(roster.duties)
    inputs = live_inputs(roster.month)
    slot = Slot(params["brand"], params["process"])
    change = preview(inputs, entries, day, slot, params["employee"], params["action"],
                     params["scope"], following_work(inputs.dates[-1]))
    event = roster.events.order_by("-pk").values_list("pk", flat=True).first()
    details = [event, roster.duties[day.isoformat()], encode({day: change.duties}),
               [(r.slot.brand, r.slot.process, r.required, r.before, r.after) for r in change.counts]]
    fingerprint = sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()
    return day, change, fingerprint


@require_POST
@permission_required(CHANGE, raise_exception=True)
def preview_edit(request, pk):
    roster = get_object_or_404(SavedRoster, pk=pk)
    if roster.status != SavedRoster.Status.DRAFT:
        return HttpResponse("Reopen the roster before editing it.", status=409)
    try:
        params = {key: request.POST[key] for key in ("day", "brand", "process", "employee", "action", "scope")}
        day, change, fingerprint = project(roster, params)
    except (KeyError, ValueError) as exc:
        return HttpResponseBadRequest(str(exc))
    token = signing.dumps([pk, request.user.pk, params, fingerprint], salt=PREVIEW_SALT)
    return render(request, "roster/preview.html", {
        "roster": roster, "day": day, "params": params, "change": change, "token": token,
    })


@require_POST
@permission_required(CHANGE, raise_exception=True)
@transaction.atomic
def save_edit(request, pk):
    roster = get_object_or_404(SavedRoster.objects.select_for_update(), pk=pk)
    if roster.status != SavedRoster.Status.DRAFT:
        return HttpResponse("Reopen the roster before editing it.", status=409)
    try:
        signed_pk, actor, params, expected = signing.loads(request.POST.get("preview", ""), salt=PREVIEW_SALT)
    except signing.BadSignature:
        return HttpResponseBadRequest("Open a fresh preview before saving.")
    if (signed_pk, actor) != (pk, request.user.pk):
        return HttpResponseBadRequest("Open a preview for this roster and account.")
    try:
        day, change, actual = project(roster, params)
    except ValueError as exc:
        return HttpResponse(f"Review the gap again. {exc}", status=409, content_type="text/plain")
    if expected != actual:
        return HttpResponse("Staffing changed. Review a fresh preview.", status=409)
    roster.duties.update(encode({day: change.duties}))
    roster.save(update_fields=["duties"])
    return redirect("/?month=" + roster.month.strftime("%Y-%m"))
