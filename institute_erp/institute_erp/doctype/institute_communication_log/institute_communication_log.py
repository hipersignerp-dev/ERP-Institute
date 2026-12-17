import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class InstituteCommunicationLog(Document):
    def after_insert(self):
        if self.direction == "Outbound" and self.status == "Queued":
            frappe.enqueue("institute_erp.messaging.deliver", log=self.name, enqueue_after_commit=True)
