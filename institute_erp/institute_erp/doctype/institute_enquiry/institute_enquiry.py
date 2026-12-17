import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

CLOSED = ("Admitted", "Not Interested")


class InstituteEnquiry(Document):
    def before_insert(self):
        if not self.counsellor:
            self.counsellor = frappe.session.user
        self.append("activities", {"activity": "Enquiry created", "activity_date": nowdate(), "by_user": frappe.session.user})

    def validate(self):
        if self.stage == "Admitted" and not self.admission:
            frappe.throw(_("An enquiry becomes Admitted only when its Admission is approved."))
        if not self.is_new() and self.has_value_changed("stage"):
            self.append("activities", {"activity": f"Moved to {self.stage}", "activity_date": nowdate(), "by_user": frappe.session.user})
        if self.next_followup and self.stage not in CLOSED and not self.is_new() and self.has_value_changed("next_followup"):
            if getdate(self.next_followup) < getdate(nowdate()):
                frappe.throw(_("Follow-up date cannot be in the past"))

    def after_insert(self):
        # Duplicate-mobile hint for counsellors
        dup = frappe.db.count("Institute Enquiry", {"mobile": self.mobile, "name": ["!=", self.name]})
        if dup:
            frappe.msgprint(_("Another enquiry already exists with this mobile number."), indicator="orange", alert=True)

    def log(self, text):
        self.append("activities", {"activity": text, "activity_date": nowdate(), "by_user": frappe.session.user})

    @frappe.whitelist()
    def make_admission(self):
        """Enquiry -> Admission (draft), prefilled. No re-entry of data."""
        if self.admission:
            return self.admission
        adm = frappe.get_doc({
            "doctype": "Institute Admission", "enquiry": self.name, "applicant_name": self.student_name,
            "mobile": self.mobile, "email": self.email, "place": self.place, "qualification": self.qualification,
            "course": self.course, "branch": self.branch,
        })
        adm.insert()
        self.db_set("admission", adm.name)
        self.db_set("stage", "Admission Pending")
        return adm.name
