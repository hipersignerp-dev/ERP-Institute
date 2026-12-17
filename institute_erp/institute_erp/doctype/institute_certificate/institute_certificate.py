import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_url, flt


class InstituteCertificate(Document):
    def validate(self):
        st = frappe.db.get_value("Institute Student", self.student, ["status", "balance", "course"], as_dict=True)
        if self.is_new():
            if self.certificate_type == "Course Completion":
                if st.status != "Completed":
                    frappe.throw(_("Student must have completed the course (status Completed)."))
                if flt(st.balance) > 0 and "Institute Admin" not in frappe.get_roles():
                    frappe.throw(_("Fee balance {0} is outstanding. Clear it before issuing the certificate.").format(st.balance))
                failed = frappe.db.sql(
                    """select count(*) from `tabInstitute Exam Mark` m join `tabInstitute Exam` x on x.name=m.parent
                       where m.student=%s and x.docstatus=1 and x.exam_name='Final Exam' and m.result='Fail'""", self.student)[0][0]
                if failed:
                    frappe.throw(_("Student has a failed Final Exam result."))
            if frappe.db.exists("Institute Certificate", {"student": self.student, "certificate_type": self.certificate_type, "status": "Valid"}):
                frappe.throw(_("A valid {0} certificate already exists for this student.").format(self.certificate_type))

    def after_insert(self):
        self.db_set("verification_url", get_url(f"/api/method/institute_erp.api.verify_certificate?number={self.name}"))
