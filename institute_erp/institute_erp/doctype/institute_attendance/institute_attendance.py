import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

from institute_erp.utils import (branch_scope_users, notify, refresh_student_attendance, settings)


class InstituteAttendance(Document):
    def validate(self):
        if getdate(self.attendance_date) > getdate(nowdate()):
            frappe.throw(_("Attendance cannot be marked for a future date"))
        if frappe.db.exists("Institute Attendance", {"batch": self.batch, "attendance_date": self.attendance_date,
                                                    "docstatus": ["<", 2], "name": ["!=", self.name or ""]}):
            frappe.throw(_("Attendance for batch {0} on {1} already exists").format(self.batch, self.attendance_date))
        seen = set()
        for r in self.entries:
            if r.student in seen:
                frappe.throw(_("Row {0}: duplicate student {1}").format(r.idx, r.student))
            seen.add(r.student)
            if frappe.db.get_value("Institute Student", r.student, "batch") != self.batch:
                frappe.throw(_("Row {0}: {1} is not in batch {2}").format(r.idx, r.student, self.batch))
        c = {s: 0 for s in ("Present", "Absent", "Late", "Leave")}
        for r in self.entries:
            c[r.status] += 1
        self.present_count, self.absent_count, self.late_count, self.leave_count = c["Present"], c["Absent"], c["Late"], c["Leave"]

    def on_submit(self):
        self.refresh_students()
        th = settings().attendance_threshold or 75
        low = [r.student_name for r in self.entries if refresh_student_attendance(r.student) < th]
        if low:
            notify(branch_scope_users(self.branch, ["Institute Principal", "Institute Admin"]),
                   f"{len(low)} student(s) below {th}% attendance in {self.batch}", self.doctype, self.name,
                   ", ".join(low[:10]))

    def on_cancel(self):
        self.refresh_students()

    def refresh_students(self):
        for r in self.entries:
            refresh_student_attendance(r.student)
