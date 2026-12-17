# Deployment and recovery

The app has not been run on a bench yet. Install it on a **staging** site first. Do not install on production until the staging checks below pass.

## 0. Before anything

1. Take a full backup of the site (files and database) from Frappe Press (Site → Backups → Schedule/Take backup) and download it.
2. Create a staging site (a new site on the same bench group, or a Press "Create staging" copy of instituteerp.hipersignerp.cloud). All steps below happen there.
3. Check the bench group is Frappe/ERPNext v15. The app declares `required_apps = erpnext` and v15 dependencies.

## 1. Put the code in a repository

Push this folder to a private GitHub repository (the repo root is the folder that contains `pyproject.toml`). Keep credentials out of the repo; the app contains none.

## 2. Add it in Frappe Press

1. Bench Group → Apps → Add App → from GitHub → choose the repository and branch.
2. Deploy the bench group (this builds a new bench image; the existing sites keep running on the old one until you update them).
3. Staging Site → Apps → Install App → Institute ERP. `after_install` creates the roles, the Employee custom fields (`is_trainer`, `institute_branch`, `monthly_salary`) and 12 Integration rows with status "Not Configured". It creates no branches, courses, students or demo records.

If a migrate error appears, open Press → Site → Jobs → the failed job log, or run `bench --site <site> migrate` and `bench --site <site> console` and send the traceback.

## 3. First-time setup on staging

1. Desk → Institute Settings: set Company, institute name, contact details, current Academic Year (create one first under Institute Academic Year), attendance threshold, grade scale.
2. Create Institute Branch records (branch code becomes the record id).
3. Create users and give each the matching role: Institute Admin, Institute Director, Institute Principal, Admission Counsellor, Institute Accountant, Institute Trainer, Institute HR Manager, Placement Officer.
4. **Branch isolation:** for each non-admin user, add User Permissions on Institute Branch (and Company if the site hosts several institutes). Filters then apply everywhere automatically. Admin users get none.
5. Student and parent logins: create the User with role Institute Student or Institute Parent and put the user id in the student's `user` field (or `guardian_user` for a parent). They then see only their own record in the portal.
6. Optional: Email Account (outgoing) for email messages; SMS Settings for SMS. WhatsApp and online payment gateways are not built.
7. Open `/institute-erp`. Desk also has an "Institute ERP" workspace with the reports.

## 4. Staging acceptance checklist

Run through these before production. Tick each.

- Create a branch, a course with modules, a trainer (Employee with Is Trainer), a batch. A second batch with the same trainer and overlapping schedule is rejected.
- Enquiry → convert → attach a document → approve. A Student exists with the right total fee; the enquiry shows Admitted; the batch count went up.
- Record a payment larger than the balance: rejected. Two payments at once cannot overcollect. Cancel a receipt and the balance returns.
- Mark attendance twice for the same batch and day: second is rejected. Percentage excludes Leave.
- Create an exam, enter marks above the maximum: rejected. Publish; the result is locked; grades match the scale.
- Certificate: refused while the course is not Completed, while fees are outstanding, or after a failed Final Exam. After issue, `/api/method/institute_erp.api.verify_certificate?number=...` works without login and shows no phone or email.
- Log in as a counsellor limited to Branch A: Branch B students, receipts and enquiries are invisible in the workspace, in Desk lists and by direct URL.
- Log in as a student: only their own record, receipts, results and certificates appear.
- Run each report in Desk and compare one total to the database (for example Collection Summary against the sum of submitted receipts).
- `bench --site <site> run-tests --app institute_erp` passes (fix fixtures if the site's Company setup differs).
- Check the scheduler is enabled and the daily jobs run without errors in Error Log.

## 5. Going to production

Repeat step 2 for the production site only after the checklist passes and you have a fresh backup of production. The install adds new tables and custom fields on Employee only; nothing existing is altered.

## 6. Rollback

- **Before data is entered:** Uninstall the app from the site (Site → Apps → Uninstall) or restore the pre-install backup. This removes the Institute tables; the Employee custom fields can be deleted from Customize Form.
- **After data is entered:** restore the latest backup taken before the bad change; do not uninstall, because uninstalling deletes institute records. Export needed rows first (the workspace and Desk both export CSV).
- The previous bench image remains available in Press; deploying it again returns the code to the old state.

## 7. Operating notes

- Secrets (SMS, WhatsApp, payment keys) belong in Frappe settings or site config, never in the repo or the browser.
- Large instances: the workspace loads full lists once per page load (cap 5,000 rows per table). Plan paging before passing a few thousand students.
- Rebuilding the workspace page after a prototype or adapter change: `python3 scripts/build_ui.py <prototype.html>`, then deploy.
