import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from institute_erp.utils import refresh_student_fees


class InstituteRefund(Document):
    def validate(self):
        pay = frappe.db.get_value("Institute Fee Payment", self.payment, ["student", "amount", "docstatus"], as_dict=True)
        if not pay or pay.docstatus != 1 or pay.student != self.student:
            frappe.throw(_("Choose a submitted receipt of this student."))
        done = frappe.db.sql("select coalesce(sum(amount),0) from `tabInstitute Refund` where payment=%s and docstatus=1 and name!=%s",
                             (self.payment, self.name or ""))[0][0]
        if flt(self.amount) <= 0 or flt(self.amount) > flt(pay.amount) - flt(done):
            frappe.throw(_("Refund must be between 0 and {0}").format(flt(pay.amount) - flt(done)))

    def on_submit(self):
        refresh_student_fees(self.student)

    def on_cancel(self):
        refresh_student_fees(self.student)
