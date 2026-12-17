import frappe
from frappe.utils import add_days, getdate, nowdate

from institute_erp.utils import branch_scope_users, notify, settings, users_with_roles


def update_batch_status():
    t = nowdate()
    frappe.db.sql("update `tabInstitute Batch` set status='Running' where status='Upcoming' and start_date<=%s and (end_date is null or end_date>=%s)", (t, t))
    frappe.db.sql("update `tabInstitute Batch` set status='Completed' where status in ('Upcoming','Running') and end_date<%s", t)


def followup_reminders():
    rows = frappe.get_all("Institute Enquiry",
        filters={"next_followup": ["<=", nowdate()], "stage": ["not in", ["Admitted", "Not Interested"]]},
        fields=["name", "student_name", "counsellor", "next_followup"])
    by_user = {}
    for r in rows:
        if r.counsellor:
            by_user.setdefault(r.counsellor, []).append(r)
    for user, items in by_user.items():
        notify([user], f"{len(items)} enquiry follow-up(s) due", "Institute Enquiry", items[0].name,
               ", ".join(i.student_name for i in items[:8]))


def overdue_fee_alerts():
    days = settings().overdue_after_days or 60
    rows = frappe.get_all("Institute Student",
        filters={"balance": [">", 0], "status": ["in", ["Active", "On Leave"]], "admission_date": ["<", add_days(nowdate(), -days)]},
        fields=["name", "student_name", "branch", "balance"])
    by_branch = {}
    for r in rows:
        by_branch.setdefault(r.branch, []).append(r)
    for branch, items in by_branch.items():
        notify(branch_scope_users(branch, ["Institute Accountant"]),
               f"{len(items)} student(s) with overdue fees in {branch}", "Institute Student", items[0].name,
               ", ".join(i.student_name for i in items[:8]))


def low_attendance_alerts():
    th = settings().attendance_threshold or 75
    rows = frappe.get_all("Institute Student", filters={"status": "Active", "attendance_percent": ["<", th]},
                          fields=["name", "student_name", "branch"])
    by_branch = {}
    for r in rows:
        by_branch.setdefault(r.branch, []).append(r)
    for branch, items in by_branch.items():
        notify(branch_scope_users(branch, ["Institute Principal"]),
               f"{len(items)} student(s) below {th}% attendance", "Institute Student", items[0].name)
