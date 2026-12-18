# Nagarik Voice — Progress Tracker

Tracks progress against [ROADMAP.md](ROADMAP.md). Updated at the end of each phase.

| Phase | Status |
|---|---|
| 1 — Project setup | ✅ Complete |
| 2 — Database and authentication | ✅ Complete |
| 3 — Public website | ✅ Complete |
| 4 — Citizen dashboard | ✅ Complete |
| 5 — Admin dashboard | ✅ Complete |
| 6 — Department dashboard | ✅ Complete |
| 7 — Communication and feedback | ✅ Complete |
| 8 — Advanced features | ✅ Complete (awaiting review) |
| 9 — Testing and deployment | ☐ Not started |

## Phase 1 — Project setup ✅

- [x] Create project folder (now the VS Code workspace `Desktop\Nagarik Voice`; first built in `C:\Projects\nagarik-voice` and copied here on 2026-12-17)
- [x] Create virtual environment (`venv/`)
- [x] Install Django 6.0, Pillow and python-dotenv (`requirements.txt`)
- [x] Create the Django project (`nagarik_voice/`) and apps: `core`, `accounts`, `departments`, `complaints`, `notifications`, `dashboards`
- [x] Configure settings: secrets from `.env`, `Asia/Kathmandu` time zone, templates/static/media folders
- [x] Set up Tailwind CSS v4 with npm (`npm run build:css`)
- [x] Base layout (`templates/base.html`) and a basic home page
- [x] `.gitignore`, `.env.example`, README
- [x] Checks: `manage.py check` has no issues; 3 tests pass; the dev server serves the home page and CSS

**Deliberately not done yet:** `migrate`. The custom User model must exist before the first migration (Phase 2).

## Phase 2 — Database and authentication ✅

- [x] Custom user model (`accounts.User`) created before the first migration: email login, `role` (Citizen / Government administrator / Department staff), optional phone
- [x] SQLite configured; first `migrate` done
- [x] Registration (citizens only; admin and staff accounts are created by an administrator), login, logout
- [x] Profile page, edit profile, change password
- [x] Role-based access control: `@role_required(...)` and `RoleRequiredMixin` in `accounts/permissions.py`, plus a 403 "Access denied" page
- [x] Django admin page for users (role filter and search)
- [x] Checks: 26 tests pass; live sign-up → profile tested on the dev server

**Left for later phases:** linking staff to a department, and the Municipality model (Phase 5); sending users to their dashboard after login (Phases 4–6).

## Phase 3 — Public website ✅

- [x] Navigation (desktop + mobile menu, current page highlighted) and footer
- [x] Home page: live counts, short "how it works", categories with report counts, 3 most recent complaints
- [x] About and How It Works pages (7 steps + meaning of every status)
- [x] Contact page (email from `CONTACT_EMAIL` in `.env`, emergency numbers note)
- [x] Public complaints page: category/status filters, 12 per page, empty states; rejected reports and reporter details are never shown
- [x] `Complaint` and `Location` models (needed for real data on the public page), with automatic reference numbers like `NV-2026-000001`; managed in Django admin until Phase 4
- [x] Responsive layouts checked with screenshots at desktop and mobile widths
- [x] Checks: 41 tests pass

## Phase 4 — Citizen dashboard ✅

- [x] Citizen dashboard (`/dashboard/citizen/`): counts (total, open, resolved, rejected) and recent complaints; after login each user is sent to their role's page (`/dashboard/`)
- [x] Complaint submission form (`/complaints/new/`), citizens only
- [x] Photo uploads: 1–3 photos, JPEG/PNG/WebP only, 5 MB each, checked with Pillow, saved under random file names (`ComplaintImage`, type initial/progress/resolution)
- [x] Location: browser GPS button + click/drag pin on a Leaflet map (OpenStreetMap tiles), address and ward; coordinates must be inside Nepal
- [x] My Complaints list (status filter, paging) and complaint detail page (photos, map); citizens can only open their own (others get 404)
- [x] Tracking timeline from the `StatusHistory` table (Submitted entry created on submit; admin/staff changes add to it in Phases 5–7)
- [x] Leaflet 1.9.4 stored in `static/vendor/leaflet/` (`npm run vendor` copies it from node_modules)
- [x] Checks: 61 tests pass; live test of login → submit with a photo → detail page; screenshots checked

## Phase 5 — Admin dashboard ✅

- [x] Admin overview (`/dashboard/admin/`): needs review, reviewed-but-unassigned, open high priority, counts by status, open work per department, list waiting for review
- [x] All complaints (`/manage/complaints/`): queue tabs, search (reference/title/address), filters (status, category, priority, department incl. "not assigned"), paging
- [x] Complaint management page: review, reject with a required reason (shown to the citizen), undo a rejection, set priority, change status
- [x] Status rules in `complaints/workflow.py`; every change is recorded in the timeline. Admins cannot mark a complaint Resolved (only staff with evidence, Phase 6)
- [x] Assign / reassign to a department and optionally one staff member (`Assignment` history table); timeline names the department only, not the staff member
- [x] Departments (`/manage/departments/`) and staff accounts (`/manage/staff/`): create, edit, deactivate
- [x] `Municipality` model seeded with Bharatpur Metropolitan City (data migration); departments belong to a municipality
- [x] Citizen detail page now shows the assigned department and the rejection reason
- [x] Checks: 91 tests pass; live admin walkthrough (create department → create staff → review → priority → assign → reject) and screenshots checked

## Phase 6 — Department dashboard ✅

- [x] Staff land on `/work/`: open and resolved work for their department, "only assigned to me" filter, high priority first
- [x] Work page: details, map + OpenStreetMap link, photos, timeline
- [x] Start work (Assigned → In Progress), progress notes with optional photos (`ProgressUpdate`, shown to the citizen)
- [x] Mark resolved: completion details + at least one after-repair photo required
- [x] Staff of other departments get 404; rules in `complaints/workflow.py`
- [x] Checks: 99 tests pass

## Phase 7 — Communication and feedback ✅

- [x] In-app notifications (`/notifications/`, bell with unread count): submission, review/status change, rejection (with reason), assignment, work started, progress, resolution, reopening, feedback
- [x] Status history: every change recorded and shown as the timeline (built in Phases 4–6)
- [x] Citizen feedback after resolution: fixed yes/no, rating 1–5, comment; once per resolution
- [x] "Not fixed" reopens the complaint and notifies admins and the department
- [x] Email notifications: every in-app notification is also emailed (printed in the terminal in development; SMTP settings in `.env`)
- [x] Checks: 113 tests pass

## Phase 8 — Advanced features ✅

- [x] Public issue map (`/complaints/map/`): markers coloured by status, popups, same filters as the list; no personal data sent
- [x] Analytics (`/dashboard/admin/analytics/`, Chart.js in `static/vendor/chartjs/`): totals, resolution rate, average days to resolve, average rating, complaints per month, by category, by status (each chart has a table view), department performance table
- [x] Duplicate-report help: admin complaint page lists same-category reports within 150 m and 30 days
- [x] Export: CSV download of the filtered admin complaint list (Excel-safe)
- [x] Better search/filters: public search + ward filter; admin date range
- [x] Checks: 125 tests pass; charts and map checked in screenshots

## Phase 9 — Testing and deployment 🔄

- [x] All roles and permissions: an access test checks every role against every protected area
- [x] End-to-end lifecycle test: register, submit, review, assign, start, progress, resolve, "not fixed" reopen, reassign, resolve, confirm
- [x] Image and location handling: covered by the earlier tests (type, size, count, Nepal bounds)
- [x] Security review: `check --deploy` is clean. HTTPS redirect, secure cookies, HSTS, nosniff, referrer policy, CSRF trusted origins
- [x] Production config:
  - [x] PostgreSQL through `DATABASE_URL`
  - [x] WhiteNoise static files; the Tailwind source is excluded
  - [x] Gunicorn
  - [x] Uploaded media served when `DJANGO_SERVE_MEDIA` is on
- [x] Frontend:
  - [x] Custom 404 and 500 pages
  - [x] Favicon
  - [x] Mobile layout checked at 375 px
  - [x] Visual refresh: real photos (home and categories, Wikimedia Commons, credited on About), citizen photos on complaint cards, category and step icons, Mukta font (English + Nepali)
- [x] README deployment steps
- [x] Additions requested during Phase 9:
  - [x] Demo accounts and 6 demo complaints (`seed_demo`)
  - [x] English/Nepali website (404 texts, `translations` command)
  - [x] Roman → Nepali typing on forms
  - [x] Maps: Leaflet + OpenStreetMap only (free, no API key); admin map of all complaints
- [x] Checks: 135 tests pass
- [ ] Deploy and test the live website (hosting provider to be chosen)
- [ ] Screenshots, database diagram, demo data and GitHub publish

## Notes and decisions

- Statuses: Submitted, Under Review, Assigned, In Progress, Resolved, Reopened, plus **Rejected** (approved addition).
- A **Municipality** model, seeded with Bharatpur, so more municipalities can be added later (approved addition).
- Leaflet and Chart.js are stored locally in `static/vendor/` when their phases start (Phase 4 and Phase 8).
