import frappe
from frappe import _
from frappe.model.document import Document


class InstituteBranch(Document):
    def on_trash(self):
        if frappe.db.exists("Institute Student", {"branch": self.name}) or frappe.db.exists("Institute Batch", {"branch": self.name}):
            frappe.throw(_("Branch has students or batches. Disable it instead."))
