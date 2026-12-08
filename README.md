# TapLokal – Web-Based Civic Ticketing and Localized Emergency Alerts

## Deployment Link
https://taplokal.onrender.com

## Test Accounts
| Role     | Username     | Password        |
|----------|--------------|-----------------|
| Resident | kenbucog     | heheboi1232     |
| Staff    | neilasedilla | neilkiller1232  |

## Features
**Standard features (Project Development 1):** registration, login/logout,
role-based dashboards (Resident / Staff), and user profile.

**Core feature (Project Development 2): Hazard Reporting**
Residents report a barangay hazard (flood, downed wires, uncollected trash, …) by choosing
a hazard type, pinning the location on a map, entering the street address and description,
and optionally uploading a photo. They can search/filter their reports, watch each report's
status timeline, and edit or delete a report while it is still *Pending*.
Barangay staff see every report in the Admin Panel, search and filter them by keyword,
status, type, and date, open a report to update its status (Pending → In Review → Resolved)
with remarks, and manage the hazard types (add, edit, activate/deactivate).
Legacy casualty columns remain stored to preserve existing report data, but are not exposed
in the resident or staff report interface.

Business rules implemented: only logged-in residents can file reports; each report is linked
to its author; residents only see and change their own reports; edit/delete only while
Pending (BR-11); every status is logged with who and when (BR-17); latitude/longitude and
status are enforced by CHECK constraints (BR-07, BR-08, BR-09); inactive hazard types cannot
be chosen for new reports and hazard types are deactivated, never deleted (BR-10); only staff
can change statuses (BR-18).

## Announcements
Staff post, edit, and delete barangay announcements and emergency alerts, optionally with an
expiry date (BR-19: it must be later than the posting date). Residents see the current
announcements, with emergency alerts shown first, on their own page and on their dashboard.

## Notifications
Residents receive in-app notifications when a new announcement or emergency alert is posted
and when staff change the status of one of their hazard reports. The navbar shows the unread
count, and notifications can be opened (which marks them as read) or all marked as read at
once. Each notification comes from exactly one source, an announcement or a status change (BR-20).

## Structure
- `taplokal/` – settings and root URLs
- `accounts/` – custom user, registration, login/logout, profile
- `dashboard/` – role dashboards and the custom admin panel (Django admin is not used)
- `reports/` – hazard types, hazard reports, status history
- `announcements/` – announcements and emergency alerts
- `notifications/` – in-app notifications for residents
- `templates/` – `registration/`, `includes/`, `dashboard/`, `reports/`, base layout

## Setup
```bash
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env             # fill in your PostgreSQL / Supabase credentials
python manage.py migrate         # also seeds the default hazard types
python manage.py createsuperuser # first staff account (superusers are STAFF)
python manage.py runserver
```
Residents sign up at `/accounts/signup/`. Uploaded photos are saved in `media/` (not committed).

## Deployment
TapLokal runs as a standard WSGI app (`gunicorn taplokal.wsgi`). The included `Procfile`
works on Render, Railway, Heroku, and similar hosts.

1. **Environment variables** (set in the host's dashboard, never in git; see `.env.example`):
   `SECRET_KEY` (50+ random characters), `DEBUG=False`, `ALLOWED_HOSTS=<your-domain>`,
   `CSRF_TRUSTED_ORIGINS=https://<your-domain>`, `BEHIND_PROXY=True`, and the `DB_*` values.
2. **Build command:** `pip install -r requirements.txt`
   **Start command:** `gunicorn taplokal.wsgi` (the `release` line in the `Procfile` runs
   `migrate`; otherwise run `python manage.py migrate` once).
3. **First staff account:** `python manage.py createsuperuser` (run it in the host's shell).
   Residents sign up at `/accounts/signup/`.
4. **Photos:** most hosts delete local files on every deploy. For persistent photos set the
   `AWS_*` variables (S3 or Supabase Storage) or attach a persistent disk mounted at `media/`.
   Photos are only ever served to the report's author and to staff, never from a public URL.

Security settings (HTTPS redirect, HSTS, secure cookies) turn on automatically when
`DEBUG=False`. Verify with `python manage.py check --deploy`.
