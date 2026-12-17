import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from institute_erp.utils import grade_for, notify, pass_percentage, refresh_student_scores, users_with_roles


class InstituteExam(Document):
    def validate(self):
        if flt(self.max_marks) <= 0:
            frappe.throw(_("Max Marks must be positive"))
        pp = flt(self.pass_percentage) or pass_percentage()
        self.pass_percentage = pp
        seen = set()
        for r in self.marks:
            if r.student in seen:
                frappe.throw(_("Row {0}: duplicate student").format(r.idx))
            seen.add(r.student)
            if frappe.db.get_value("Institute Student", r.student, "batch") != self.batch:
                frappe.throw(_("Row {0}: {1} is not in batch {2}").format(r.idx, r.student, self.batch))
            if r.marks_obtained in (None, ""):
                r.percentage, r.grade, r.result = None, "", ""
                continue
            if flt(r.marks_obtained) < 0 or flt(r.marks_obtained) > flt(self.max_marks):
                frappe.throw(_("Row {0}: marks must be between 0 and {1}").format(r.idx, self.max_marks))
            r.percentage = round(flt(r.marks_obtained) / flt(self.max_marks) * 100, 1)
            r.grade = grade_for(r.percentage)
            r.result = "Pass" if r.percentage >= pp else "Fail"

    def before_submit(self):
        if not self.marks or any(r.marks_obtained in (None, "") for r in self.marks):
            frappe.throw(_("Enter marks for every student before publishing results."))

    def on_submit(self):
        for r in self.marks:
            refresh_student_scores(r.student)
        notify(users_with_roles(["Institute Principal"]), f"Results published: {self.exam_name} ({self.batch})", self.doctype, self.name)

    def on_cancel(self):
        for r in self.marks:
            refresh_student_scores(r.student)
