import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from institute_erp.utils import notify, refresh_student_fees, settings, users_with_roles


class InstituteFeePayment(Document):
    def validate(self):
        if flt(self.amount) <= 0:
            frappe.throw(_("Amount must be greater than zero"))
        # lock the student row so two cashiers cannot over-collect at the same moment
        st = frappe.db.get_value("Institute Student", self.student, ["total_fee", "paid", "status"], as_dict=True, for_update=True)
        if st.status == "Dropped":
            frappe.throw(_("Cannot collect fees from a dropped student"))
        balance = flt(st.total_fee) - flt(st.paid)
        if self.docstatus == 0 and flt(self.amount) > balance + 0.005:
            frappe.throw(_("Amount {0} exceeds outstanding balance {1}").format(self.amount, balance))
        self.balance_before = balance
        self.balance_after = balance - flt(self.amount)

    def on_submit(self):
        refresh_student_fees(self.student)
        if settings().create_payment_entry:
            self.make_payment_entry()
        notify(users_with_roles(["Institute Accountant"]), f"Payment {self.name}: {self.amount} from {self.student_name}",
               self.doctype, self.name)

    def on_cancel(self):
        refresh_student_fees(self.student)
        if self.payment_entry and frappe.db.get_value("Payment Entry", self.payment_entry, "docstatus") == 1:
            frappe.get_doc("Payment Entry", self.payment_entry).cancel()

    def make_payment_entry(self):
        s = settings()
        if not (s.fee_income_account and s.receipt_bank_account and s.company):
            frappe.throw(_("Set Company, Fee Income Account and Receipt Account in Institute Settings, or turn off 'Create Payment Entry'."))
        customer = self.ensure_customer(s)
        pe = frappe.new_doc("Payment Entry")
        pe.payment_type = "Receive"
        pe.company = s.company
        pe.posting_date = self.payment_date
        pe.party_type = "Customer"
        pe.party = customer
        pe.paid_from = frappe.db.get_value("Company", s.company, "default_receivable_account")
        pe.paid_to = s.receipt_bank_account
        pe.paid_amount = pe.received_amount = flt(self.amount)
        pe.reference_no = self.reference_no or self.name
        pe.reference_date = self.payment_date
        pe.remarks = f"Institute fee receipt {self.name} - {self.student_name}"
        pe.insert(ignore_permissions=True)
        pe.submit()
        self.db_set("payment_entry", pe.name)

    def ensure_customer(self, s):
        name = frappe.db.get_value("Customer", {"customer_name": f"{self.student_name} ({self.student})"})
        if name:
            return name
        c = frappe.get_doc({"doctype": "Customer", "customer_name": f"{self.student_name} ({self.student})",
                            "customer_type": "Individual", "customer_group": s.fee_customer_group or "Individual",
                            "territory": "All Territories"})
        c.insert(ignore_permissions=True)
        return c.name
