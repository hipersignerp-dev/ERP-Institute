"""Shared business rules for the Institute ERP. All sensitive calculations live on the server."""
import json

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

DEFAULT_SCALE = [[90, "A+"], [80, "A"], [70, "B+"], [60, "B"], [50, "C"], [40, "D"], [0, "F"]]


def settings():
    return frappe.get_cached_doc("Institute Settings")


def pass_percentage():
    return flt(settings().pass_percentage) or 40


def grade_for(pct):
    try:
        scale = json.loads(settings().grade_scale or "[]") or DEFAULT_SCALE
    except Exception:
        scale = DEFAULT_SCALE
    for minimum, grade in sorted(scale, key=lambda x: -x[0]):
        if pct >= minimum:
            return grade
    return "F"


def fee_status(total, paid):
    if flt(total) - flt(paid) <= 0:
        return "Paid"
    return "Pending" if flt(paid) <= 0 else "Partial"


def refresh_student_fees(student):
    """paid = submitted receipts - submitted refunds. Single source of truth for balances."""
    paid = frappe.db.sql(
        "select coalesce(sum(amount),0) from `tabInstitute Fee Payment` where student=%s and docstatus=1", student
    )[0][0]
    refunded = frappe.db.sql(
        "select coalesce(sum(amount),0) from `tabInstitute Refund` where student=%s and docstatus=1", student
    )[0][0]
    total = flt(frappe.db.get_value("Institute Student", student, "total_fee"))
    net = flt(paid) - flt(refunded)
    frappe.db.set_value("Institute Student", student, {
        "paid": net, "balance": total - net, "fee_status": fee_status(total, net),
    }, update_modified=False)
    return net


def refresh_student_attendance(student):
    """% = (Present+Late) / (Present+Late+Absent). Leave days are excluded from the denominator."""
    rows = frappe.db.sql(
        """select e.status, count(*) from `tabInstitute Attendance Entry` e
           join `tabInstitute Attendance` a on a.name=e.parent
           where e.student=%s and a.docstatus=1 group by e.status""", student)
    c = {s: n for s, n in rows}
    attended = c.get("Present", 0) + c.get("Late", 0)
    total = attended + c.get("Absent", 0)
    pct = round(attended / total * 100, 1) if total else 100
    frappe.db.set_value("Institute Student", student, "attendance_percent", pct, update_modified=False)
    return pct


def refresh_student_scores(student):
    avg = frappe.db.sql(
        """select avg(m.percentage) from `tabInstitute Exam Mark` m
           join `tabInstitute Exam` x on x.name=m.parent
           where m.student=%s and x.docstatus=1 and m.marks_obtained is not null""", student)[0][0]
    frappe.db.set_value("Institute Student", student, "average_score", round(flt(avg), 1), update_modified=False)


def refresh_batch_enrolled(batch):
    if not batch:
        return
    n = frappe.db.count("Institute Student", {"batch": batch, "status": ["not in", ["Dropped"]]})
    frappe.db.set_value("Institute Batch", batch, "enrolled", n, update_modified=False)


def users_with_roles(roles):
    if isinstance(roles, str):
        roles = [roles]
    users = frappe.get_all("Has Role", filters={"role": ["in", roles], "parenttype": "User"}, pluck="parent")
    return [u for u in set(users) if u not in ("Administrator", "Guest")
            and frappe.db.get_value("User", u, "enabled")]


def notify(users, subject, doctype=None, name=None, message=None):
    """In-app notification (Notification Log). Never raises - alerts must not break transactions."""
    for user in set(users or []):
        try:
            frappe.get_doc({
                "doctype": "Notification Log", "for_user": user, "type": "Alert",
                "subject": subject, "email_content": message, "document_type": doctype, "document_name": name,
            }).insert(ignore_permissions=True)
        except Exception:
            frappe.log_error(title="Institute ERP notify failed")


def branch_scope_users(branch, roles):
    """Users with the role who are allowed to see this branch (no branch user-permission = all branches)."""
    out = []
    for u in users_with_roles(roles):
        allowed = frappe.get_all("User Permission", filters={"user": u, "allow": "Institute Branch"}, pluck="for_value")
        if not allowed or branch in allowed:
            out.append(u)
    return out


DAY_SETS = {
    "Mon-Fri": {0, 1, 2, 3, 4},
    "Mon-Sat": {0, 1, 2, 3, 4, 5},
    "Weekend": {5, 6},
}


def schedule_label(days, start, end):
    def t(v):
        s = str(v or "")[:5]
        h, m = (s.split(":") + ["00"])[:2]
        return f"{int(h)}:{m}" if h.isdigit() else s
    return f"{days} {t(start)}-{t(end)}"
