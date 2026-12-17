import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from institute_erp.utils import fee_status, refresh_batch_enrolled


class InstituteStudent(Document):
    def validate(self):
        batch = frappe.db.get_value("Institute Batch", self.batch, ["course", "branch", "capacity", "enrolled"], as_dict=True)
        if batch.course != self.course:
            frappe.throw(_("Batch {0} does not belong to course {1}").format(self.batch, self.course))
        if not self.branch:
            self.branch = batch.branch
        if self.is_new():
            if not self.flags.from_admission and batch.capacity and batch.enrolled >= batch.capacity:
                frappe.throw(_("Batch {0} is full").format(self.batch))
            if not flt(self.total_fee):
                course = frappe.get_cached_doc("Institute Course", self.course)
                self.total_fee = flt(course.total_payable) - flt(self.discount)
        else:
            old = self.get_doc_before_save()
            if old and old.batch != self.batch:
                if batch.capacity and batch.enrolled >= batch.capacity:
                    frappe.throw(_("Batch {0} is full").format(self.batch))
            if old and old.total_fee != self.total_fee and not (frappe.session.user == "Administrator" or "Institute Admin" in frappe.get_roles()):
                frappe.throw(_("Only an Institute Admin can change the fee total."))
        self.balance = flt(self.total_fee) - flt(self.paid)
        self.fee_status = fee_status(self.total_fee, self.paid)

    def after_insert(self):
        refresh_batch_enrolled(self.batch)

    def on_update(self):
        old = self.get_doc_before_save()
        if old and old.batch != self.batch:
            refresh_batch_enrolled(old.batch)
        refresh_batch_enrolled(self.batch)

    def on_trash(self):
        if frappe.db.exists("Institute Fee Payment", {"student": self.name, "docstatus": ["!=", 2]}):
            frappe.throw(_("Student has payment records and cannot be deleted (data-retention rule). Set status to Dropped."))
        refresh_batch_enrolled(self.batch)
