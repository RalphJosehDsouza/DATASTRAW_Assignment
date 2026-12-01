# DATASTRAW Assignment — Smart Roster Management System

Django admin provides editable employee, pod, brand, process, qualification, calendar and absence records. Monthly generation uses those records, date-effective eligibility and the previous saved month's last six workdays. The demo assumes six rest days before the first available month. The manager page displays daily duties, shortages and invalid assignments; opening an existing month loads the saved draft.

## First local run (Windows Command Prompt)

Build the image, then copy the example and edit the three values for your own PostgreSQL database and local hostname. Keep the database URL unquoted. The owner file is ignored by Git and Docker.

```cmd
docker build -t datastraw-roster:review .
copy .env.owner.example .env.owner
notepad .env.owner
docker run --rm --env-file .env.owner datastraw-roster:review python manage.py migrate
docker run --rm --env-file .env.owner datastraw-roster:review python manage.py seed_demo --demo-id assessment
docker run --rm -it --env-file .env.owner datastraw-roster:review python manage.py createsuperuser
docker run --rm --env-file .env.owner -p 8000:8000 datastraw-roster:review
```

Open http://localhost:8000/ and sign in with the local owner account. Choose February 2027 and click Generate. For a reviewer account, grant staff login and the required roster permissions. Changes to catalog inputs are reflected when a saved draft is revalidated.

### Try a coverage repair

1. Open a working day in the saved draft. In the admin, record an approved absence for someone assigned that day.
2. Reopen the month and select **Find cover** on one of the new gaps. The list shows each eligible person's current duties and which processes they can cover at this brand.
3. Preview cover for one process or all qualifying gaps at this brand. Review the assignments being added or removed and each process's required, before and after counts.
4. Select **Save roster edit** and reopen the day. The save rechecks current leave, allocations, daily commitments and the six-day work limit before updating the selected date. If someone approves leave for the replacement after preview, the save returns a conflict and the manager can choose again.

Viewing suggestions requires the view permission on saved rosters. Previewing or saving an edit also requires the change permission.

### Publish and reopen a roster

Run `python manage.py migrate` in the updated application environment to apply migration 0003. Existing saved months start as drafts. On the month page, select **Validate full month**. The review includes required and credited staff for every open process, even when nobody is assigned.

A manager can publish a clean month immediately after review. If coverage is short, enter a reason for each dated process gap. Duty and consecutive-work violations block both publication paths. The server repeats validation on submission and asks for a new review if the underlying roster or coverage changed.

Published duties are locked. **Reopen for editing** preserves the duties and records the manager and time. The publication history displays previous reasons with the staffing counts accepted at that time. Each subsequent publication requires a fresh review. Viewers can validate and inspect history. Managers with both saved-roster view and change permissions can publish and reopen.

The seed includes 32 employees, four pods, 25 brands and 90 brand/process pairs. Carry out manual changes using stable employee, brand and process names for this checkpoint; saved duties currently use these names as keys.

## C1 · Target-image test

Build with the Docker Linux engine. Tests live under `roster/tests`. The Dockerfile runs the Django suite after installing the pinned dependencies, as the same non-root user that serves requests. The tests use isolated settings. No Neon URL or owner credentials are required for this gate.

```powershell
docker build -t datastraw-roster:review .
docker run --rm datastraw-roster:review python manage.py test roster -v 2
```

The suite includes daily coverage, a seven-day solve using the monthly model, timeout handling, probe HTTP behavior and the manager repair workflow. Run the dependency-free tests with `python -m unittest roster.tests.test_coverage roster.tests.test_month_data roster.tests.test_catalog_rules roster.tests.test_repairs -v`. A hand-constructed feasible roster verifies the fixture and validator for 28, 29 and 31 days independently of CP-SAT. The hosted request exercises the full month on the running web instance.

## C3 · Hosted capacity decision

Deploy the Dockerfile on Render Free. Set the application DATABASE_URL, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS and a private ROSTER_PROBE_TOKEN as service environment variables. With the token unset the probe is disabled. Open /health/ to check PostgreSQL readiness. Use an actual Render service URL and the owner token in the local environment for the following commands. The public page cannot launch probes anonymously.

```powershell
$base = $env:ROSTER_BASE_URL.TrimEnd('/')
$auth = @{ Authorization = "Bearer $env:ROSTER_PROBE_TOKEN" }
Invoke-RestMethod "$base/health/"
foreach ($month in @('2027-02', '2027-03', '2028-02')) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $result = Invoke-RestMethod -Method Post -Headers $auth -Uri "$base/ops/solver-probe/?month=$month"
    $timer.Stop()
    $result | Add-Member -NotePropertyName request_seconds -NotePropertyValue $timer.Elapsed.TotalSeconds
    $result | ConvertTo-Json -Depth 8
}
```

Run the warm sequence twice on the same deployment. Save the commit, month, end-to-end request time, returned generator + validation time, CP-SAT time/status, process peak RSS, gaps and invalid entries. The Linux VmHWM measure is the process lifetime high-water mark, including Django; correlate each run with instance memory and any restarts in the host dashboard. A killed request, timeout or missing measurement must be recorded as a failed or incomplete run. Use dashboard evidence for OOM failures that cannot return JSON.

Project targets are **20 s per warm request and 400 MiB process peak** with zero invalid duties and zero baseline shortages. The response's passes_probe flag checks server time, validation and process peak; check client time, restart count and host memory separately. CP-SAT starts with one worker and a 12 s solver budget. Render documents 0.1 CPU and 512 MB RAM for the free web plan. [Render compute plans](https://render.com/docs/compute-plans)

The probe generates in memory, does not reset or publish a draft, and returns 409 while another probe is in flight. Its fixed test cases are suitable for comparing builds. A pass measures solver capacity only. At C3 integration repeat through the manager's actual Generate action against database-loaded inputs and verify the saved month by ID and revalidation (R12/R13).

If too slow, first remove model variables for forced/closed assignments, then solve independent brand groups linked by shared qualifications while retaining all dates in each group. Bound total time across all groups and rerun the same probe. If splitting by time becomes necessary, carry committed boundary days and retain adequate lookahead; independently validate the complete merged month. Timeouts can only return a feasible candidate if independently validated. Never substitute the saved walkthrough fixture for a requested generation. C6 repeats the hosted workflow as a release regression.

## Local database readiness

Copy `.env.owner.example` to `.env.owner` and supply your own unquoted values. Run `docker run --rm --env-file .env.owner -p 8000:8000 datastraw-roster:review`. A successful request to /health/ returns 200; a failed database query returns 503.

