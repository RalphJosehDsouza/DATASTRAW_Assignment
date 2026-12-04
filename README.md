# DATASTRAW Smart Roster Management System

A Django application for scheduling employees across brands and processes. A manager can generate a monthly roster, find understaffed process-days, preview relief assignments, and publish the reviewed month.

## Run locally on Windows

Use Docker with Linux containers and a PostgreSQL database. The image pins Python 3.13.18 on Debian Trixie. The application pins Django 5.2.19, OR-Tools 9.14.6206, psycopg 3.3.9, Waitress 3.0.2, and WhiteNoise 6.12.0.

```cmd
docker build -t datastraw-roster:review .
copy .env.owner.example .env.owner
notepad .env.owner
```

Enter the unquoted PostgreSQL connection URL, a private Django secret key, and the allowed hostnames in `.env.owner`. The example contains placeholders. If an owner file already exists, edit it directly.

```cmd
docker run --rm --env-file .env.owner datastraw-roster:review python manage.py migrate
docker run --rm --env-file .env.owner datastraw-roster:review python manage.py seed_demo --demo-id assessment
docker run --rm -it --env-file .env.owner datastraw-roster:review python manage.py createsuperuser
docker run --rm --env-file .env.owner -p 8000:8000 datastraw-roster:review
```

Open [the monthly roster](http://localhost:8000/), sign in with the staff account, choose February 2027, and select **Generate monthly roster**. Running the seed command again keeps existing catalog edits.

### Restore the assessment walkthrough

Use a dedicated fictional assessment database. Between reviews, the owner can restore February 2027 from the checked-in assignments. Run this from Windows CMD with the owner environment file pointed at that database.

```cmd
docker run --rm --env-file .env.owner -e ROSTER_DEMO_MODE=assessment datastraw-roster:review python manage.py reset_demo --demo-id assessment
```

The command restores the seeded catalog defaults and regular and relief allocations. It clears recurring minima on the seeded processes, February overrides and extra holidays, and the February portions of temporary demo allocations and absences. It replaces February's saved duties and publication history with a draft. Other saved months and reviewer accounts are preserved. Shared catalog defaults apply wherever those records are used.

The owner command loads explicit assignments from [the February fixture](roster/demo/february_2027.csv). Each row lists the dates on which a named employee covers one brand/process pair. After saving, the command independently validates coverage and rest, then verifies a checksum of the draft status, assignments, holidays and daily employee states. A mismatch rolls back the transaction.

**Walkthrough for Monday, 8 February.** Open Cedar to see Asha covering four processes. Kite CS has Ben and Cy, and Dev is free. Approve leave for Asha on that date, open Cedar’s CS gap and preview Dev for all qualifying gaps. Save the edit and check that all four Cedar processes return to 1/1 while Kite CS remains at 2/2.

## Manager workflow

1. **Configure demand and availability.** In Django admin, set brand calendars, process staffing minima, dated or weekday overrides, employee allocations, fixed offs, and approved absences.
2. **Generate and inspect.** Open the month dashboard at `/roster/`. Choose a date to inspect the company, a pod, a brand, or a process. Select an employee to open their full monthly calendar. The gap list and publication review cover the entire month with any filter active.
3. **Repair a gap.** Approve leave for an assigned worker, return to the month, and select **Find cover**. Preview relief for one process or all qualifying gaps at that brand for that day. The preview shows each assignment change and the required, before, and after staff counts. Saving checks availability again.
4. **Validate and publish.** Select **Validate full month** to review every open process. A clean month can be published immediately. A coverage shortage requires a separate reason for that date and process. An illegal duty or a work streak longer than six days blocks publication.
5. **Reopen a published month.** **Reopen for editing** unlocks the assignments. Publication history retains the manager, time, accepted counts, and reasons. Publishing again requires a fresh review.

Give reviewer accounts staff login and the saved-roster view permission. Generating also requires the add permission. Editing, publishing, and reopening require the change permission. Catalog edits use the corresponding Django admin permissions.

## Roster views

| View | What it shows |
| --- | --- |
| Company | Every employee on the chosen date, with availability, assigned processes, and the number of distinct employees credited to at least one process. |
| Pod | Employees grouped under their pod and lead, with the same daily headcount and an optional pod filter. |
| Brand | Each process at the brand, including empty and closed processes. Rows show credited employees, required staff, and a link to find cover for a shortage. |
| Process | The same coverage counts grouped by process across brands. |
| Employee | Every date in the month, including assigned duties, approved leave, comp-off, fixed offs, holidays, and unassigned days. A free day required to avoid a seven-day work streak is labeled **Weekly rest**. |

## Assumptions

| Scheduling decision | Implemented behavior |
| --- | --- |
| Unit of work | A person can cover multiple qualified processes at one brand on one date. Each process credits that person once. A person can work at most one brand per day. |
| Preferred days off | Set an optional preferred weekday in the employee’s admin record. The solver minimizes missing headcount first, then the number of employees working a preferred day off, counted once per employee per date. A fixed off always excludes work. Managers can see preference warnings in cover suggestions, edit previews, the dashboard, and the publication review. A preference warning alone permits clean publication. |
| Demand precedence | A process calendar overrides its brand calendar. A recurring weekday minimum applies on open days. A dated minimum has final precedence and can explicitly open or close a process. |
| Weekly rest | Each Monday–Sunday week requires one day of rest. Under **Organization rest policy** in Django admin, approved leave and comp-off count by default. Turn the setting off to require a separate rest day when one is available. A fully absent week is exempt. A fixed off or a day when every allocated process is closed can still supply rest during leave. |
| Month boundaries | Every non-working day breaks the six-day work streak. Generation, validation and repairs check adjacent saved duties. The demo assumes six non-working dates before the first saved month. Unsaved future dates remain available for rest, subject to known absences. |
| Demo staffing | The fictional seed contains 32 employees, four pods, 25 brands, and 90 brand/process pairs. Of the 20 brands with one regular owner, 18 close on Sundays and public holidays. The other two have designated relief and process-specific calendars. |
| Saved assignments | Employee, brand, and process names are keys in saved duties. Keep these names stable while working with a saved month. |

## Tests and diagnostics

The Docker build checks migration consistency and runs the Django test suite against an isolated SQLite database. To rerun it in the built image:

```cmd
docker run --rm datastraw-roster:review python manage.py test roster -v 2
```

`GET /health/` checks PostgreSQL connectivity in the deployed application. For a free-host capacity check, set `ROSTER_PROBE_TOKEN` on the service and send it as a bearer token to `POST /ops/solver-probe/?month=2027-02`. Supported months are February and March 2027 and February 2028. The probe runs the monthly solver on a synthetic 32-person catalog and returns solver status, elapsed time, validation results, and Linux process peak memory. The targets are 20 seconds and 400 MiB with zero baseline gaps or violations. Use the manager's Generate action to exercise database-backed scheduling.

## Assessment questions

**1. How did you model employees, brands, processes, pods, and their relationships?**

Each employee belongs to a pod, which can name one of its members as lead. A brand/process pair carries its minimum staffing and calendar override. A dated allocation links an employee to that pair as a regular or relief worker.

**2. How does your system generate a roster and determine whether it satisfies the required constraints?**

CP-SAT chooses eligible assignments across the month, subject to availability, one brand per worker per day, and the consecutive-work limit. It minimizes total missing staff. An independent validator recomputes coverage and violations from the proposed duties before saving them.

**3. How did you handle the difference between single-resource brands and brands with multiple employees?**

The same allocation model covers both. One qualified owner can cover four processes at their brand on one day. A process with a minimum of two needs two distinct qualified people, even if one of them also covers another process.

**4. What happens when an employee manages all processes for a brand but is unavailable on a required working day?**

If Asha's leave is approved, each affected Cedar process loses her staffing credit. A manager can preview which gaps a qualified relief worker would close. Remaining gaps stay visible. Publication requires removal or repair of illegal duties and an acknowledgment for each remaining shortage.

**5. How does your system handle conflicting requirements or insufficient staffing?**

The validator flags cross-brand assignments, duplicates, closed processes, unavailable or unqualified workers, and excessive work streaks. Understaffing is measured separately. A manager can publish with documented shortages only after hard violations are resolved.

**6. Which parts of the process did you automate, and which did you leave under human control? Why?**

The application automates generation, coverage counts, conflict checks, and candidate lookup. Managers set staffing policy, approve leave, select repairs, and take responsibility for publishing with a gap.

**7. If the company doubled its team and brand count, what would you change about your solution?**

I would measure database load time, solver time, and peak memory on the larger catalog. If solving dominates, I would split independent groups of brands that share no qualified employees, solve each group across the full month, and validate the combined roster.

**8. If you had one additional week to work on this, what would you improve first?**

I would add a preview for swapping rest days across a week. It would show which gaps a swap resolves, whose other assignments change, and whether the revised week still meets the rest limit.
