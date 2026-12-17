import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class InstituteAcademicYear(Document):
    def validate(self):
        if getdate(self.end_date) <= getdate(self.start_date):
            frappe.throw(_("End Date must be after Start Date"))

    def on_update(self):
        if self.is_current:
            frappe.db.sql("update `tabInstitute Academic Year` set is_current=0 where name!=%s", self.name)
            frappe.db.set_single_value("Institute Settings", "current_academic_year", self.name)
