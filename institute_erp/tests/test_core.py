"""Core business-rule tests. Run on a staging bench:  bench --site <site> run-tests --app institute_erp

NOT EXECUTED in the environment this app was written in (no bench there). Fixtures assume a site with one
Company; adjust `_company()` if needed.
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate


def _company():
    return frappe.db.get_single_value("Global Defaults", "default_company") or frappe.get_all("Company", pluck="name")[0]


def _branch(code="TST"):
    if frappe.db.exists("Institute Branch", code):
        return code
    return frappe.get_doc({"doctype": "Institute Branch", "branch_name": "Test " + code, "branch_code": code, "company": _company()}).insert().name


def _course(code="TSTC"):
    n = frappe.db.get_value("Institute Course", {"course_code": code})
    if n:
        return n
    return frappe.get_doc({"doctype": "Institute Course", "course_name": "Test Course", "course_code": code, "course_fee": 10000,
                           "admission_fee": 1000, "registration_fee": 500, "exam_fee": 500, "duration": "3 Months"}).insert().name


def _batch(course, branch, capacity=2):
    return frappe.get_doc({"doctype": "Institute Batch", "batch_name": "TST-B-" + frappe.generate_hash(length=4), "course": course, "branch": branch,
                           "start_date": nowdate(), "end_date": add_days(nowdate(), 90), "capacity": capacity, "status": "Running",
                           "schedule_days": "Mon-Fri", "start_time": "09:00:00", "end_time": "11:00:00"}).insert().name


def _student(course, batch, branch, mobile):
    return frappe.get_doc({"doctype": "Institute Student", "student_name": "T " + mobile, "mobile": mobile, "course": course, "batch": batch,
                           "branch": branch, "admission_date": nowdate()}).insert().name


class TestCore(FrappeTestCase):
    def setUp(self):
        self.branch, self.course = _branch(), _course()
        self.batch = _batch(self.course, self.branch)

    def test_fee_cannot_exceed_balance(self):
        s = _student(self.course, self.batch, self.branch, "9000000001")
        total = frappe.db.get_value("Institute Student", s, "total_fee")
        p = frappe.get_doc({"doctype": "Institute Fee Payment", "student": s, "amount": total + 1, "mode": "Cash", "payment_date": nowdate(), "payment_type": "Installment"})
        p.insert()
        self.assertRaises(frappe.ValidationError, p.submit)

    def test_balance_recomputed_from_receipts(self):
        s = _student(self.course, self.batch, self.branch, "9000000002")
        total = frappe.db.get_value("Institute Student", s, "total_fee")
        p = frappe.get_doc({"doctype": "Institute Fee Payment", "student": s, "amount": 1000, "mode": "Cash", "payment_date": nowdate(), "payment_type": "Installment"})
        p.insert(); p.submit()
        self.assertEqual(frappe.db.get_value("Institute Student", s, "balance"), total - 1000)
        p.cancel()
        self.assertEqual(frappe.db.get_value("Institute Student", s, "balance"), total)

    def test_attendance_percentage_excludes_leave(self):
        s = _student(self.course, self.batch, self.branch, "9000000003")
        for i, status in enumerate(["Present", "Absent", "Leave"]):
            a = frappe.get_doc({"doctype": "Institute Attendance", "batch": self.batch, "attendance_date": add_days(nowdate(), -i),
                                "entries": [{"student": s, "status": status}]})
            a.insert(); a.submit()
        self.assertEqual(frappe.db.get_value("Institute Student", s, "attendance_percent"), 50)

    def test_certificate_blocked_until_completed(self):
        s = _student(self.course, self.batch, self.branch, "9000000004")
        c = frappe.get_doc({"doctype": "Institute Certificate", "student": s, "certificate_type": "Course Completion"})
        self.assertRaises(frappe.ValidationError, c.insert)

    def test_public_verify_reveals_no_contact_data(self):
        from institute_erp.api import verify_certificate
        self.assertEqual(verify_certificate("DOES-NOT-EXIST"), {"valid": False})
