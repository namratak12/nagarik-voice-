# Nagarik Voice — Complete Project Roadmap

> **Your Community. Your Voice. Our Responsibility.**
>
> This file is the source of truth for the project. Progress is tracked in [PROGRESS.md](PROGRESS.md).

## Project purpose

A web-based civic issue reporting and management platform. Citizens can report public infrastructure problems with photos and locations, while municipal administrators and department staff can review, assign, track and resolve those reports with progress updates and completion evidence.

**Planned stack:** Python • Django • HTML • CSS • JavaScript • Tailwind CSS • SQLite/PostgreSQL • Leaflet • OpenStreetMap

## 1. Project overview

Nagarik Voice connects citizens with local authorities through a transparent complaint lifecycle. A citizen reports an issue, the authority reviews it, assigns it to the responsible department, the department records progress, and the citizen can see whether the issue has actually been resolved.

**Example workflow**

1. A citizen notices a pothole and takes a photograph.
2. The citizen submits a title, description, category, photo and GPS/manual location.
3. The complaint receives a unique reference number and starts with Submitted status.
4. An administrator reviews the report and assigns it to the relevant department or staff member.
5. Department staff update progress and add remarks or evidence.
6. When work is complete, staff upload an after-repair photo and mark it Resolved.
7. The citizen views the update and can confirm the result or report that the issue remains unresolved.

## 2. User roles and permissions

| Role | Main responsibilities |
|---|---|
| Citizen | Register/login; submit complaints; upload photos; set location; track own reports; receive updates; provide feedback. |
| Government administrator | Review reports; reject invalid/duplicate reports with a reason; set priority; manage departments and staff; assign complaints; monitor progress and analytics. |
| Department staff | View assigned work; inspect issue details; add progress remarks; upload evidence; update work status; submit completion details. |

## 3. Problem categories

- **Roads and transportation:** potholes, damaged roads, broken footpaths.
- **Electricity and public lighting:** broken streetlights, damaged public poles.
- **Drainage and sanitation:** blocked drains, overflowing sewage, public waste issues.
- **Water supply:** leaking pipes, damaged public taps and water infrastructure.
- **Public facilities:** damaged parks, benches, playgrounds and shared spaces.
- **Other infrastructure:** fallen poles and other public infrastructure problems.

## 4. Pages and dashboards

**Public website:** Home • About Nagarik Voice • How It Works • Public Complaints • Contact • Login and Registration

**Citizen dashboard:** Dashboard overview • Submit a complaint • My complaints • Complaint details and tracking timeline • Notifications • Profile settings

**Government administrator dashboard:** Overview and analytics • All complaints • Pending/review queues • Complaint details • Department management • Staff management • Assignments • Status and priority management • Resolution verification • Reports

**Department staff dashboard:** Assigned complaints • Complaint details and location • Progress updates • Upload repair evidence • Submit completion details

## 5. Core features

- **Complaint submission:** Title, description, category, photo(s), location, unique complaint ID, submission date and initial Submitted status.
- **Photo uploads:** Validate file type and size; store uploaded images safely; distinguish initial evidence from resolution evidence.
- **Location and maps:** Use browser geolocation with permission, allow manual map selection, store latitude/longitude and address, and display reports on a Leaflet map using OpenStreetMap tiles.
- **Complaint tracking:** Show current status, assigned department, progress remarks, status history and timestamps.
- **Government management:** Review, search, filter, set priority, reject with reason, assign to department/staff and update status.
- **Department workflow:** Staff see assigned reports, record work progress, attach evidence and submit completion details.
- **Notifications:** In-app notifications for submission, review, assignment, progress, resolution and rejection. Add email later if needed.
- **Public complaints view:** Show public issue summaries, categories, locations and statuses while hiding personal citizen information.
- **Feedback and verification:** After resolution, citizens can provide feedback, confirm the fix or indicate that the issue is still unresolved.

## 6. Complaint status lifecycle

| Status | Meaning |
|---|---|
| Submitted | The citizen has sent the complaint. |
| Under Review | An administrator is checking the report. |
| Assigned | The responsible department or staff member has been selected. |
| In Progress | The department has started working on the issue. |
| Resolved | The department reports the work complete and supplies evidence. |
| Reopened (optional) | The citizen or administrator indicates the issue is not actually fixed. |
| Rejected *(approved addition)* | An administrator rejected the report as invalid or duplicate, with a reason. |

## 7. Database design (planned Django models)

| Model | Information stored |
|---|---|
| User | Citizen, administrator and staff accounts; role and profile information. |
| Municipality *(approved addition)* | Municipality name; starts with Bharatpur, more can be added later. |
| Department | Department name, description and contact information. |
| Complaint | Reporter, title, description, category, status, priority, timestamps and reference number. |
| ComplaintImage | Complaint image file, image type (initial/progress/resolution) and upload time. |
| Location | Complaint address/area, latitude and longitude. |
| Assignment | Complaint, assigned department, assigned staff, assigned by and assignment date. |
| StatusHistory | Previous/new status, changed by, remarks and timestamp. |
| Comment or ProgressUpdate | Progress notes and updates associated with a complaint. |
| Notification | Recipient, message, related complaint, read state and timestamp. |
| Feedback | Citizen rating, comments and whether the issue is still unresolved. |

## 8. Technology stack

| Technology | Purpose |
|---|---|
| Python | Main programming language. |
| Django | Backend framework, routing, authentication, forms and ORM. |
| HTML | Page structure. |
| CSS and Tailwind CSS | Styling and responsive layouts (built with the Tailwind CLI through npm). |
| JavaScript | Interactive UI and browser geolocation/map interactions. |
| SQLite | Simple database for early development. |
| PostgreSQL | Recommended production database. |
| Leaflet + OpenStreetMap | Interactive maps and issue markers (Leaflet stored locally in `static/vendor`). |
| Chart.js | Analytics charts (stored locally in `static/vendor`). |
| Git + GitHub | Version control, backups and collaboration. |

## 9. Security and privacy

- Use Django password hashing and authentication.
- Enforce role-based permissions on every protected view and action.
- Citizens can view and manage only their own private complaint records.
- Keep CSRF protection enabled and validate all form input on the server.
- Validate image file extensions/content types and limit upload size.
- Prevent unauthorized users from changing complaint status or assignments.
- Do not expose citizens' phone numbers, email addresses or other personal details on public pages.
- Use environment variables for secret keys and database credentials in production.
- Use HTTPS in production and configure secure cookie settings.

## 10. Development phases and checklist

**Phase 1 — Project setup**
- Create project folder
- Create and activate virtual environment
- Install Django and required packages
- Create Django project and apps
- Configure settings, URLs and templates/static folders

**Phase 2 — Database and authentication**
- Plan custom user model and roles before first migration
- Configure SQLite for development
- Implement registration, login and logout
- Create profile pages
- Implement role-based access control

**Phase 3 — Public website**
- Build navigation and footer
- Build home page
- Build About and How It Works pages
- Build public complaints page
- Make layouts responsive

**Phase 4 — Citizen dashboard**
- Build citizen dashboard
- Build complaint submission form
- Implement image uploads and validation
- Implement GPS and manual map location
- Build My Complaints and complaint detail pages
- Build complaint tracking timeline

**Phase 5 — Admin dashboard**
- Build admin overview
- Display and filter all complaints
- Review and reject reports with reasons
- Create departments and staff
- Assign complaints and set priority
- Manage complaint status

**Phase 6 — Department dashboard**
- Show assigned complaints
- Display complaint details and location
- Add progress updates
- Upload completion photos
- Submit resolution details

**Phase 7 — Communication and feedback**
- Implement in-app notifications
- Implement status history
- Implement citizen feedback
- Allow unresolved issues to be flagged/reopened
- Add email notifications if time permits

**Phase 8 — Advanced features**
- Public interactive issue map
- Complaint analytics and charts
- Basic duplicate-report review support
- Export reports
- Improve search and filters

**Phase 9 — Testing and deployment**
- Test all user roles and permissions
- Test complaint lifecycle end-to-end
- Test image and location handling
- Fix errors and review security
- Configure production database and environment
- Deploy and test live website
- Prepare README, screenshots and demo

## 11. Testing plan

| Test area | Expected result |
|---|---|
| Registration and login | Valid users can register and sign in; invalid credentials are rejected. |
| Complaint creation | Valid complaint details are saved and a unique reference is generated. |
| Image upload | Allowed image files are accepted; invalid or oversized files are rejected. |
| Location | Coordinates and selected address are saved and displayed correctly. |
| Permissions | Citizens cannot access another citizen's private complaint or admin actions. |
| Assignment | Admin can assign a complaint to the correct department/staff. |
| Status updates | Authorized staff can update status and history is recorded. |
| Resolution evidence | Completion image and remarks appear on the complaint timeline. |
| Feedback | Citizen feedback is stored and linked to the complaint. |

## 12. MVP, complete version and advanced version

- **MVP — first working version:** Authentication, citizen complaint submission, photos, location, admin complaint management, assignments and basic status tracking.
- **Complete version:** Department staff dashboard, progress history, notifications, resolution photos, citizen feedback and reopening workflow.
- **Advanced version:** Public interactive map, analytics, duplicate-report assistance, email notifications, report exports and deployment improvements.

## 13. UI/UX direction

- Use a clean, modern civic-tech visual style rather than a generic template.
- Make the website responsive on mobile, tablet and desktop.
- Use consistent typography, spacing, colors and navigation.
- Make complaint status visually clear and consistent.
- Design useful loading, empty, success and error states.
- Keep forms easy to understand and accessible.

## 14. Deployment and final deliverables

- Configure PostgreSQL and production environment variables.
- Configure static files and uploaded media storage.
- Set secure production settings and HTTPS.
- Deploy the Django application to a suitable hosting provider.
- Test the live site using citizen, administrator and staff accounts.
- Publish source code and setup instructions in GitHub.
- Prepare project documentation, screenshots, database diagram and a short demonstration.

## 15. Important project decisions

- **Recommended initial scope:** start with one municipality (for example, Bharatpur) and design the data model so more municipalities can be added later.
- **Government integration:** unless a municipality formally participates and provides access, the project should demonstrate the government workflow using administrator and department-staff accounts. Do not claim that real government offices receive reports automatically.
- **Resolution integrity:** a staff member marking a report Resolved should provide remarks and completion evidence. Citizen feedback can flag an issue that remains unresolved.
- **Location privacy:** show only the public issue location and non-sensitive complaint details on public pages; protect reporter identity and contact details.

## 16. Development workflow

- Decide which files will be created or modified before major changes.
- Build one feature at a time and run the project after each meaningful change.
- Ask for beginner-friendly explanations of models, views, URLs, templates and forms.
- Review changes and test permissions instead of blindly accepting generated code.
- Use Git commits after each working milestone so you can return to a stable version.
- Do not put real passwords, API keys or secret credentials into prompts or source code.

**Suggested first milestone:** set up the Django project, create the custom user model and roles, configure the database, and make registration/login work. Do not start with maps, charts or advanced automation. First make the foundation reliable, then build the citizen complaint workflow, and finally add the government and department workflows.

## Agreed working rules (2026-12-16)

- Important changes are documented in simple English and Roman Nepali.
- Pause after every phase for review and approval before the next phase.
- Make a Git commit at the end of each completed phase.
- Deployment is done together in Phase 9.
