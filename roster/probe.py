"""Owner-triggered, read-only hosting probe using the monthly generator."""
import hmac
import os
import time
from pathlib import Path
from threading import Lock

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .month_data import benchmark_month
from .month_solver import generate_month
from .month_validation import validate_month

_gate = Lock()
MONTHS = {"2027-02": (2027, 2), "2027-03": (2027, 3), "2028-02": (2028, 2)}


def peak_rss_mib():
    path = Path("/proc/self/status")
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return round(int(line.split()[1]) / 1024, 1)
    return None


def run_probe(month):
    started = time.perf_counter()
    inputs = benchmark_month(*MONTHS[month])
    candidate = generate_month(inputs)
    report = validate_month(inputs, candidate.entries) if candidate.entries is not None else None
    elapsed = time.perf_counter() - started
    peak = peak_rss_mib()
    valid = report is not None and not report["violations"] and not report["shortages"]
    return {
        "month": month, "days": len(inputs.dates), "employees": len(inputs.employees),
        "brands": len({s.brand for s in inputs.eligible}), "solver_status": candidate.status,
        "solver_seconds": round(candidate.solver_seconds, 3), "elapsed_seconds": round(elapsed, 3),
        "process_lifetime_peak_rss_mib": peak, "validation": report,
        "commit": os.environ.get("RENDER_GIT_COMMIT"),
        "passes_probe": valid and elapsed <= 20 and peak is not None and peak <= 400,
    }


@csrf_exempt  # Owner bearer token only. This endpoint does not use cookie authentication.
@require_POST
def probe(request):
    expected = os.environ.get("ROSTER_PROBE_TOKEN")
    supplied = request.headers.get("Authorization", "")
    if not expected or not hmac.compare_digest(supplied.encode(), f"Bearer {expected}".encode()):
        return JsonResponse({"error": "unavailable"}, status=403)
    month = request.GET.get("month", "")
    if month not in MONTHS:
        return JsonResponse({"error": "Unsupported probe month"}, status=400)
    if not _gate.acquire(blocking=False):
        return JsonResponse({"error": "A probe is running"}, status=409)
    try:
        return JsonResponse(run_probe(month))
    finally:
        _gate.release()
