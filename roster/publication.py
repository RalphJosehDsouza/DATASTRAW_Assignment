"""Whole-month review and the manager's publish/reopen actions."""
import json

from django.contrib.auth.decorators import permission_required
from django.core.signing import Signer
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_POST

from .drafts import decode, live_inputs
from .models import SavedRoster
from .month_validation import validate_month


MANAGE = ("roster.view_savedroster", "roster.change_savedroster")


def review_month(roster, actor):
    report = validate_month(live_inputs(roster.month), decode(roster.duties), include_coverage=True)
    gaps = [row for row in report["coverage"] if row["credited"] < row["required"]]
    event = roster.events.order_by("-pk").values_list("pk", flat=True).first()
    payload = json.dumps([roster.pk, actor.pk, event, roster.duties, report["coverage"], report["violations"], report["warnings"]],
                         sort_keys=True, separators=(",", ":"))
    return {"roster": roster, "report": report, "gaps": gaps,
            "review": Signer(salt="roster.publication").signature(payload)}


def month_page(roster):
    return redirect("/?month=" + roster.month.strftime("%Y-%m"))


@require_POST
@permission_required("roster.view_savedroster", raise_exception=True)
def validate(request, pk):
    roster = get_object_or_404(SavedRoster, pk=pk)
    return render(request, "roster/publication.html", review_month(roster, request.user))


@require_POST
@permission_required(MANAGE, raise_exception=True)
@transaction.atomic
def publish(request, pk):
    roster = get_object_or_404(SavedRoster.objects.select_for_update(), pk=pk)
    if roster.status != SavedRoster.Status.DRAFT:
        return HttpResponse("This roster has already been published.", status=409)
    current = review_month(roster, request.user)
    error = ""
    status = 409
    if not constant_time_compare(current["review"], request.POST.get("review", "")):
        error = "The roster has changed. Review the current month before publishing."
    elif current["report"]["violations"]:
        error = "Resolve the duty or rest violations before publishing."
    else:
        acknowledgments = []
        for i, row in enumerate(current["gaps"]):
            reason = request.POST.get(f"reason_{i}", "").strip()
            if not reason:
                error = "Enter a reason for every gap."
                status = 400
                break
            acknowledgments.append({**row, "reason": reason})
        if not error:
            roster.status = SavedRoster.Status.WITH_GAPS if acknowledgments else SavedRoster.Status.PUBLISHED
            roster.save(update_fields=["status"])
            roster.events.create(actor=request.user, state=roster.status, gaps=acknowledgments)
            return month_page(roster)
    return render(request, "roster/publication.html", {**current, "error": error}, status=status)


@require_POST
@permission_required(MANAGE, raise_exception=True)
@transaction.atomic
def reopen(request, pk):
    roster = get_object_or_404(SavedRoster.objects.select_for_update(), pk=pk)
    if roster.status != SavedRoster.Status.DRAFT:
        roster.status = SavedRoster.Status.DRAFT
        roster.save(update_fields=["status"])
        roster.events.create(actor=request.user, state=roster.status)
    return month_page(roster)
