import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from institute_erp.utils import notify, refresh_batch_enrolled, users_with_roles


class InstituteAdmission(Document):
    def validate(self):
        course = frappe.get_cached_doc("Institute Course", self.course)
        batch = frappe.db.get_value("Institute Batch", self.batch, ["course", "branch", "capacity", "enrolled", "status"], as_dict=True)
        if batch.course != self.course:
            frappe.throw(_("Batch {0} does not belong to course {1}").format(self.batch, self.course))
        if batch.status == "Completed":
            frappe.throw(_("Batch {0} is completed").format(self.batch))
        if not self.branch:
            self.branch = batch.branch
        if flt(self.discount) < 0 or flt(self.discount) > flt(course.total_payable):
            frappe.throw(_("Discount must be between 0 and the fee payable ({0})").format(course.total_payable))
        self.total_fee = flt(course.total_payable) - flt(self.discount)
        if frappe.db.exists("Institute Student", {"mobile": self.mobile, "course": self.course, "status": ["in", ["Active", "On Leave"]]}):
            frappe.throw(_("An active student with this mobile is already enrolled in this course."))

    def before_submit(self):
        if self.status != "Documents Verified":
            frappe.throw(_("Verify the documents before approving the admission."))
        if not self.documents or not all(d.verified for d in self.documents):
            frappe.throw(_("Every uploaded document must be marked Verified."))
        b = frappe.db.get_value("Institute Batch", self.batch, ["capacity", "enrolled"], as_dict=True)
        if b.capacity and b.enrolled >= b.capacity:
            frappe.throw(_("Batch {0} is full ({1}/{2})").format(self.batch, b.enrolled, b.capacity))

    def on_submit(self):
        """Approval: creates the Student with the fee schedule, links the enquiry, notifies."""
        st = frappe.get_doc({
            "doctype": "Institute Student", "student_name": self.applicant_name, "gender": self.gender, "dob": self.dob,
            "mobile": self.mobile, "email": self.email, "place": self.place, "qualification": self.qualification,
            "address": self.address, "guardian_name": self.guardian_name, "guardian_mobile": self.guardian_mobile,
            "course": self.course, "batch": self.batch, "branch": self.branch, "admission": self.name,
            "admission_date": self.admission_date, "total_fee": self.total_fee, "discount": self.discount,
            "academic_year": frappe.db.get_single_value("Institute Settings", "current_academic_year"),
        })
        st.flags.from_admission = True
        st.insert(ignore_permissions=True)
        self.db_set("student", st.name)
        if self.enquiry:
            enq = frappe.get_doc("Institute Enquiry", self.enquiry)
            enq.admission = self.name
            enq.stage = "Admitted"
            enq.log(f"Converted to admission {self.name} / student {st.name}")
            enq.save(ignore_permissions=True)
        notify(users_with_roles(["Institute Admin", "Institute Principal"]),
               f"New admission confirmed: {self.applicant_name}", "Institute Student", st.name)

    def on_cancel(self):
        if not self.student:
            return
        if frappe.db.exists("Institute Fee Payment", {"student": self.student, "docstatus": 1}):
            frappe.throw(_("Student has receipts. Cancel/refund the payments first."))
        frappe.db.set_value("Institute Student", self.student, "status", "Dropped")
        refresh_batch_enrolled(self.batch)
        if self.enquiry:
            frappe.db.set_value("Institute Enquiry", self.enquiry, {"stage": "Admission Pending", "admission": None})
