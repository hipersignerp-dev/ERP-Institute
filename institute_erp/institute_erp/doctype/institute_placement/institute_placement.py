import frappe
from frappe import _
from frappe.model.document import Document


class InstitutePlacement(Document):
    def validate(self):
        status = frappe.db.get_value("Institute Student", self.student, "status")
        if not self.internship and status not in ("Completed",):
            frappe.throw(_("Placements open after course completion. Tick 'Is Internship' for an internship."))
        if self.stage == "Interview Scheduled" and not self.interview_date:
            frappe.throw(_("Set the Interview Date"))
