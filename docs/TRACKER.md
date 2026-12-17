# Development tracker

"Written" means code exists and passes static checks. Nothing has run on a Frappe bench yet, so no row is marked complete. A row becomes Complete only after its DEPLOY.md staging check passes.

| Module | Scope | Backend | Database | API | UI integration | Permissions | Testing | Completion |
|---|---|---|---|---|---|---|---|---|
| Foundation | Institute Settings, Branch, Academic Year, roles, branch/company isolation | Written | Generated | Written | Wired | Defined (User Permissions) | Static only | Not done |
| CRM | Enquiries, pipeline, follow-ups, activity log | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Admissions | Application, document upload, approval creates Student | Written | Generated | Written | Wired (real upload) | Defined | Static + stub render | Not done |
| Students | List, profile tabs, status, transfer | Written | Generated | Written | Wired | Row-level for portal | Static + stub render | Not done |
| Courses / Batches | Masters, conflict detection, real timetable | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Fees | Receipts, refunds, balance lock, reminders, PDF receipt | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Attendance | Per batch per day, % recomputed | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Examinations | Create, marks, publish, grading scale | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| LMS | Materials, assignments (no quizzes or live classes) | Written | Generated | Written | Wired | Row-level for portal | Static + stub render | Partial |
| Accounts | Receipts here, expenses from GL Entry | Written | n/a | Written | Wired | Finance roles only | Static + stub render | Not done |
| Staff / HR | Employee reuse, trainer flag; no payroll or leave (HRMS absent) | Partial | Custom fields | Written | Wired | Defined | Static + stub render | Partial |
| Inventory | Items, low stock | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Placements | Employers, placements, completion rule | Written | Generated | Written | Wired | Defined | Static + stub render | Not done |
| Communication | Logged messages; Email/SMS via configured provider; WhatsApp not built | Partial | Generated | Written | Wired | Defined | Static + stub render | Partial |
| Certificates | Rules, numbering, public verify, PDF | Written | Generated | Written | Wired | Row-level for portal | Static + stub render | Not done |
| Reports | 8 query reports, dashboard and report charts | Written | n/a | Written | Wired | Role lists on each report | Static + stub render | Not done |
| Integrations | Honest status page; no live connections | Partial | Generated | Written | Wired | Admin only | Static + stub render | Partial |
| Student / parent portal | Own record only | Written | n/a | Written | Wired | Row-level conditions | Static + stub render | Not done |

## Checks that have been run

- `scripts/validate_app.py`: DocType structure, link targets, controller classes, hook targets, adapter-to-API names (pass).
- `scripts/check_api_fields.py`: every field named in API queries exists (pass).
- Python syntax for every module, `node --check` for the built page (pass).
- `tests/ui_smoke.py`: opens every module for nine roles, plus every form, drawer and student tab, against a stubbed API, with zero JavaScript errors.

## Not done

- Any run on a Frappe bench (migrate, install, the DocType controllers, permissions, scheduler).
- `institute_erp/tests/test_core.py` has never been executed.
- Visual comparison against the prototype on a real browser with its fonts and Chart.js (charts were stubbed in the smoke test).
- WhatsApp, SMS and payment gateway integrations; HRMS payroll and leave; QR attendance; quizzes and live classes; ID card generation.
- Server-side pagination for very large lists.
