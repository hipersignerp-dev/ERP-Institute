import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class InstituteCourse(Document):
    def validate(self):
        for f in ("course_fee", "admission_fee", "registration_fee", "exam_fee"):
            if flt(self.get(f)) < 0:
                frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
        self.total_payable = flt(self.course_fee) + flt(self.admission_fee) + flt(self.registration_fee)
        if not self.total_hours and self.modules:
            self.total_hours = sum(int(m.hours or 0) for m in self.modules)

    def on_trash(self):
        if frappe.db.exists("Institute Student", {"course": self.name}) or frappe.db.exists("Institute Batch", {"course": self.name}):
            frappe.throw(_("Course has students or batches. Mark it Inactive instead of deleting."))
