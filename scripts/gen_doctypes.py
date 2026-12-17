#!/usr/bin/env python3
"""Generates the Frappe DocType JSON files (and controller stubs) for the Institute ERP app.

Run from the repo root:  python3 scripts/gen_doctypes.py
Hand-written controllers (already present) are never overwritten.
"""
import json
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "institute_erp", "institute_erp", "doctype")
MODULE = "Institute ERP"

SM, ADMIN, DIR, PRIN = "System Manager", "Institute Admin", "Institute Director", "Institute Principal"
COUN, ACC, TRN, HR = "Admission Counsellor", "Institute Accountant", "Institute Trainer", "Institute HR Manager"
PLC, STU, PAR = "Placement Officer", "Institute Student", "Institute Parent"

_n = {"i": 0}


def f(name, label=None, ft="Data", **kw):
    d = {"fieldname": name, "label": label or name.replace("_", " ").title(), "fieldtype": ft}
    d.update(kw)
    return d


def sec(label=None, **kw):
    _n["i"] += 1
    return {"fieldname": f"sec_{_n['i']}", "fieldtype": "Section Break", "label": label or "", **kw}


def col():
    _n["i"] += 1
    return {"fieldname": f"col_{_n['i']}", "fieldtype": "Column Break"}


def perms(spec, submittable=False):
    """spec: {role: letters}; r=read w=write c=create d=delete s=submit/cancel/amend e=export/print/email/report/share"""
    rows = []
    for role, letters in spec.items():
        row = {"role": role, "read": 1}
        if "w" in letters: row["write"] = 1
        if "c" in letters: row["create"] = 1
        if "d" in letters: row["delete"] = 1
        if "e" in letters:
            row.update({"export": 1, "print": 1, "email": 1, "report": 1, "share": 1})
        if "s" in letters and submittable:
            row.update({"submit": 1, "cancel": 1, "amend": 1})
        rows.append(row)
    return rows


FULL = {SM: "rwcdes", ADMIN: "rwcdes", DIR: "rwes"}


def dt(name, fields, naming="", perm=None, submittable=False, istable=False, issingle=False,
       title_field=None, search_fields=None, sort="modified", **kw):
    d = {
        "doctype": "DocType", "name": name, "module": MODULE, "custom": 0,
        "engine": "InnoDB", "editable_grid": 1, "track_changes": 0 if istable else 1,
        "sort_field": "modified", "sort_order": "DESC", "fields": fields,
        "istable": int(istable), "issingle": int(issingle), "is_submittable": int(submittable),
        "permissions": [] if istable else perms(perm or FULL, submittable),
    }
    if naming: d["autoname"] = naming
    if title_field: d["title_field"] = title_field
    if search_fields: d["search_fields"] = search_fields
    if not istable and not issingle: d["show_title_field_in_link"] = 1 if title_field else 0
    d.update(kw)
    return d


BRANCH_FIELDS = lambda: [  # branch + company stamped on every transactional doc (enables branch/institute isolation)
    f("branch", "Branch", "Link", options="Institute Branch", reqd=1, in_standard_filter=1, search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="branch.company", search_index=1),
]

DEFS = []

# ---------- foundation ----------
DEFS.append(dt("Institute Settings", [
    sec("Institute Profile"),
    f("institute_name", "Institute Name", "Data", reqd=1, default="Hipersign Institute"),
    f("company", "Company", "Link", options="Company"),
    f("contact_email", "Contact Email", "Data", options="Email"),
    f("contact_phone", "Phone", "Data"),
    col(),
    f("current_academic_year", "Current Academic Year", "Link", options="Institute Academic Year"),
    f("currency", "Currency", "Link", options="Currency", default="INR"),
    sec("Academic Rules"),
    f("attendance_threshold", "Attendance Threshold (%)", "Percent", default=75),
    f("pass_percentage", "Pass Percentage", "Percent", default=40),
    col(),
    f("grade_scale", "Grade Scale (JSON: min% → grade)", "Small Text",
      default='[[90,"A+"],[80,"A"],[70,"B+"],[60,"B"],[50,"C"],[40,"D"],[0,"F"]]'),
    sec("Fees & Accounting"),
    f("overdue_after_days", "Fee Overdue After (days from admission)", "Int", default=60),
    f("create_payment_entry", "Create ERPNext Payment Entry on receipt submit", "Check", default=0,
      description="Needs the three accounts below. Leave off until Accounts are configured."),
    f("fee_income_account", "Fee Income Account", "Link", options="Account", depends_on="create_payment_entry"),
    f("receipt_bank_account", "Default Receipt Account", "Link", options="Account", depends_on="create_payment_entry"),
    f("fee_customer_group", "Student Customer Group", "Link", options="Customer Group", depends_on="create_payment_entry"),
], issingle=True, perm={SM: "rwcd", ADMIN: "rw", DIR: "r", PRIN: "r", ACC: "r"}))

DEFS.append(dt("Institute Branch", [
    f("branch_name", "Branch Name", "Data", reqd=1, unique=1, in_list_view=1),
    f("branch_code", "Branch Code", "Data", reqd=1, unique=1, in_list_view=1),
    f("company", "Institute (Company)", "Link", options="Company", reqd=1, in_standard_filter=1),
    col(),
    f("city", "City", "Data", in_list_view=1),
    f("manager_name", "Manager", "Data"),
    f("phone", "Phone", "Data"),
    f("enabled", "Enabled", "Check", default=1),
    sec("Address"), f("address", "Address", "Small Text"),
], naming="field:branch_code", title_field="branch_name", search_fields="branch_name,city",
    perm={SM: "rwcd", ADMIN: "rwcd", DIR: "rw", PRIN: "r", COUN: "r", ACC: "r", TRN: "r", HR: "r", PLC: "r"}))

DEFS.append(dt("Institute Academic Year", [
    f("year_name", "Year", "Data", reqd=1, unique=1, in_list_view=1, description="e.g. 2025-26"),
    f("start_date", "Start Date", "Date", reqd=1, in_list_view=1),
    f("end_date", "End Date", "Date", reqd=1, in_list_view=1),
    f("is_current", "Is Current", "Check"),
], naming="field:year_name", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "rw", PRIN: "r", COUN: "r", ACC: "r", TRN: "r"}))

# ---------- academics ----------
DEFS.append(dt("Institute Course Module", [
    f("module_title", "Module", "Data", reqd=1, in_list_view=1),
    f("hours", "Hours", "Int", in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Course", [
    f("course_name", "Course Name", "Data", reqd=1, in_list_view=1),
    f("course_code", "Course Code", "Data", reqd=1, unique=1, in_list_view=1),
    f("category", "Category", "Select", options="Logistics\nIT & Software\nBusiness\nAccounting\nDesign\nLanguage", in_standard_filter=1),
    f("status", "Status", "Select", options="Active\nInactive", default="Active", in_standard_filter=1),
    col(),
    f("duration", "Duration", "Data", description="e.g. 6 Months"),
    f("total_hours", "Total Hours", "Int"),
    f("mode", "Mode", "Select", options="Classroom\nHybrid\nOnline", default="Classroom"),
    f("certificate_type", "Certificate Type", "Select", options="Certificate\nDiploma", default="Certificate"),
    sec("Fee Structure"),
    f("course_fee", "Course Fee", "Currency", reqd=1, in_list_view=1),
    f("admission_fee", "Admission Fee", "Currency", default=3000),
    f("registration_fee", "Registration Fee", "Currency", default=1500),
    col(),
    f("exam_fee", "Exam Fee", "Currency", default=2000),
    f("total_payable", "Total Payable at Admission", "Currency", read_only=1,
      description="Course + admission + registration fee (exam fee is billed with the exam)"),
    sec("Syllabus"), f("modules", "Modules", "Table", options="Institute Course Module"),
    f("description", "Description", "Text Editor"),
], naming="field:course_code", title_field="course_name", search_fields="course_name,category",
    perm={SM: "rwcd", ADMIN: "rwcd", DIR: "rw", PRIN: "rwc", COUN: "r", ACC: "r", TRN: "r", PLC: "r", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Batch", [
    f("batch_name", "Batch Name", "Data", reqd=1, unique=1, in_list_view=1, description="e.g. LSCM-PKD-03"),
    f("course", "Course", "Link", options="Institute Course", reqd=1, in_list_view=1, in_standard_filter=1),
    f("course_name", "Course Name", "Data", read_only=1, fetch_from="course.course_name"),
    *BRANCH_FIELDS(),
    col(),
    f("trainer", "Trainer", "Link", options="Employee", in_standard_filter=1),
    f("trainer_name", "Trainer Name", "Data", read_only=1, fetch_from="trainer.employee_name", in_list_view=1),
    f("classroom", "Classroom", "Data"),
    f("mode", "Mode", "Select", options="Classroom\nHybrid\nOnline", default="Classroom"),
    f("status", "Status", "Select", options="Upcoming\nRunning\nCompleted", default="Upcoming", in_list_view=1, in_standard_filter=1),
    sec("Schedule"),
    f("start_date", "Start Date", "Date", reqd=1),
    f("end_date", "End Date", "Date"),
    col(),
    f("schedule_days", "Days", "Select", options="Mon-Fri\nMon-Sat\nWeekend", default="Mon-Fri"),
    f("start_time", "Start Time", "Time", reqd=1),
    f("end_time", "End Time", "Time", reqd=1),
    sec("Capacity"),
    f("capacity", "Capacity", "Int", default=30),
    f("enrolled", "Enrolled", "Int", read_only=1, default=0),
], naming="field:batch_name", title_field="batch_name", search_fields="batch_name,course_name,trainer_name",
    perm={SM: "rwcd", ADMIN: "rwcd", DIR: "rwe", PRIN: "rwcde", COUN: "r", ACC: "r", TRN: "r", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Attendance Entry", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("status", "Status", "Select", options="Present\nAbsent\nLate\nLeave", default="Present", reqd=1, in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Attendance", [
    f("batch", "Batch", "Link", options="Institute Batch", reqd=1, in_list_view=1, in_standard_filter=1),
    f("attendance_date", "Date", "Date", reqd=1, default="Today", in_list_view=1, in_standard_filter=1),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="batch.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="batch.company"),
    col(),
    f("present_count", "Present", "Int", read_only=1),
    f("absent_count", "Absent", "Int", read_only=1),
    f("late_count", "Late", "Int", read_only=1),
    f("leave_count", "Leave", "Int", read_only=1),
    f("amended_from", "Amended From", "Link", options="Institute Attendance", read_only=1, no_copy=1),
    sec("Students"), f("entries", "Entries", "Table", options="Institute Attendance Entry", reqd=1),
], naming="ATT-.#####", submittable=True,
    perm={SM: "rwcds", ADMIN: "rwcdse", DIR: "re", PRIN: "rwcdse", TRN: "rwcse", COUN: "r"}))

DEFS.append(dt("Institute Exam Mark", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("marks_obtained", "Marks", "Float", in_list_view=1),
    f("percentage", "Percentage", "Percent", read_only=1),
    f("grade", "Grade", "Data", read_only=1, in_list_view=1),
    f("result", "Result", "Select", options="\nPass\nFail", read_only=1, in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Exam", [
    f("exam_name", "Examination", "Select", options="Module 1 Test\nMid-Term\nPractical\nFinal Exam", reqd=1, in_list_view=1),
    f("batch", "Batch", "Link", options="Institute Batch", reqd=1, in_list_view=1, in_standard_filter=1),
    f("course", "Course", "Link", options="Institute Course", read_only=1, fetch_from="batch.course"),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="batch.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="batch.company"),
    col(),
    f("exam_date", "Exam Date", "Date", reqd=1, default="Today", in_list_view=1),
    f("max_marks", "Max Marks", "Float", default=100, reqd=1),
    f("pass_percentage", "Pass %", "Percent"),
    f("amended_from", "Amended From", "Link", options="Institute Exam", read_only=1, no_copy=1),
    sec("Marks Entry"), f("marks", "Marks", "Table", options="Institute Exam Mark"),
], naming="EXM-.#####", submittable=True,
    perm={SM: "rwcds", ADMIN: "rwcdse", DIR: "re", PRIN: "rwcdse", TRN: "rwcs", COUN: "r"}))

DEFS.append(dt("Institute Learning Material", [
    f("title", "Title", "Data", reqd=1, in_list_view=1),
    f("course", "Course", "Link", options="Institute Course", reqd=1, in_list_view=1, in_standard_filter=1),
    f("batch", "Batch (optional)", "Link", options="Institute Batch"),
    col(),
    f("material_type", "Type", "Select", options="Video\nPDF\nQuiz\nLink\nLive Class", reqd=1, in_list_view=1),
    f("file", "File", "Attach"),
    f("url", "URL / Meeting Link", "Data", options="URL"),
    f("live_on", "Live Class On", "Datetime", depends_on="eval:doc.material_type=='Live Class'"),
], title_field="title", perm={SM: "rwcd", ADMIN: "rwcd", PRIN: "rwcd", TRN: "rwcd", DIR: "r", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Assignment Submission", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("submitted_on", "Submitted On", "Date", in_list_view=1),
    f("file", "File", "Attach"),
    f("marks", "Marks", "Float"),
    f("status", "Status", "Select", options="Open\nSubmitted\nGraded", default="Open", in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Assignment", [
    f("title", "Title", "Data", reqd=1, in_list_view=1),
    f("batch", "Batch", "Link", options="Institute Batch", reqd=1, in_list_view=1, in_standard_filter=1),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="batch.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="batch.company"),
    f("due_date", "Due Date", "Date", reqd=1, in_list_view=1),
    f("max_marks", "Max Marks", "Float", default=100),
    sec("Details"), f("description", "Instructions", "Text Editor"),
    f("submissions", "Submissions", "Table", options="Institute Assignment Submission"),
], naming="ASG-.#####", title_field="title", perm={SM: "rwcd", ADMIN: "rwcd", PRIN: "rwcd", TRN: "rwcd", DIR: "r"}))

# ---------- admissions & CRM ----------
DEFS.append(dt("Institute Enquiry Activity", [
    f("activity", "Activity", "Data", in_list_view=1, reqd=1),
    f("activity_date", "Date", "Date", default="Today", in_list_view=1),
    f("by_user", "By", "Link", options="User", in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Enquiry", [
    f("student_name", "Name", "Data", reqd=1, in_list_view=1),
    f("mobile", "Mobile", "Data", reqd=1, in_list_view=1, options="Phone"),
    f("email", "Email", "Data", options="Email"),
    f("stage", "Stage", "Select", in_list_view=1, in_standard_filter=1, default="New Enquiry",
      options="New Enquiry\nContacted\nCounselling Scheduled\nCounselling Completed\nInterested\nApplication Submitted\nAdmission Pending\nAdmitted\nNot Interested"),
    f("priority", "Priority", "Select", options="High\nMedium\nLow", default="Medium", in_standard_filter=1),
    col(),
    f("course", "Interested Course", "Link", options="Institute Course", reqd=1, in_list_view=1, in_standard_filter=1),
    f("course_name", "Course Name", "Data", read_only=1, fetch_from="course.course_name"),
    f("branch", "Preferred Branch", "Link", options="Institute Branch", reqd=1, in_standard_filter=1, search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="branch.company"),
    f("source", "Lead Source", "Select", reqd=1, in_standard_filter=1,
      options="Website\nFacebook\nInstagram\nWhatsApp\nGoogle Ads\nPhone Call\nWalk-in\nReferral\nCampaign"),
    sec("Counselling"),
    f("counsellor", "Counsellor", "Link", options="User", in_standard_filter=1),
    f("enquiry_date", "Enquiry Date", "Date", default="Today"),
    f("next_followup", "Next Follow-up", "Date", in_list_view=1),
    col(),
    f("qualification", "Qualification", "Select", options="\nPlus Two\nB.Com\nB.A\nB.Sc\nBBA\nDiploma\nITI\nB.Tech\nM.Com\nSSLC"),
    f("place", "Location", "Data"),
    sec("Notes & Conversion"),
    f("notes", "Notes", "Text"),
    f("admission", "Admission", "Link", options="Institute Admission", read_only=1, no_copy=1),
    sec("Activity"), f("activities", "Activity Timeline", "Table", options="Institute Enquiry Activity"),
], naming="ENQ-.#####", title_field="student_name", search_fields="student_name,mobile,course_name",
    perm={SM: "rwcdes", ADMIN: "rwcdes", DIR: "rwe", PRIN: "rwe", COUN: "rwce"}))

DEFS.append(dt("Institute Admission Document", [
    f("document_type", "Document", "Select", options="Photograph\nID Proof\nPrevious Certificate\nAddress Proof\nAdmission Form", reqd=1, in_list_view=1),
    f("file", "File", "Attach", reqd=1, in_list_view=1),
    f("verified", "Verified", "Check", in_list_view=1),
], istable=True))

DEFS.append(dt("Institute Admission", [
    f("enquiry", "Enquiry", "Link", options="Institute Enquiry", in_standard_filter=1),
    f("applicant_name", "Applicant Name", "Data", reqd=1, in_list_view=1),
    f("dob", "Date of Birth", "Date"),
    f("gender", "Gender", "Select", options="\nMale\nFemale\nOther"),
    f("mobile", "Mobile", "Data", reqd=1, options="Phone", in_list_view=1),
    f("email", "Email", "Data", options="Email"),
    col(),
    f("course", "Course", "Link", options="Institute Course", reqd=1, in_list_view=1, in_standard_filter=1),
    f("batch", "Batch", "Link", options="Institute Batch", reqd=1, in_standard_filter=1),
    *BRANCH_FIELDS(),
    f("admission_date", "Admission Date", "Date", default="Today", reqd=1),
    f("status", "Verification Status", "Select", options="Application Submitted\nDocuments Verified\nRejected",
      default="Application Submitted", in_list_view=1, in_standard_filter=1),
    sec("Personal & Guardian"),
    f("place", "Location", "Data"),
    f("qualification", "Previous Qualification", "Select", options="\nPlus Two\nB.Com\nB.A\nB.Sc\nBBA\nDiploma\nITI\nB.Tech\nM.Com\nSSLC"),
    f("address", "Address", "Small Text"),
    col(),
    f("guardian_name", "Guardian Name", "Data"),
    f("guardian_mobile", "Guardian Mobile", "Data", options="Phone"),
    sec("Fee"),
    f("discount", "Discount", "Currency", default=0),
    f("total_fee", "Fee Payable", "Currency", read_only=1),
    col(),
    f("student", "Student", "Link", options="Institute Student", read_only=1, no_copy=1),
    f("amended_from", "Amended From", "Link", options="Institute Admission", read_only=1, no_copy=1),
    sec("Documents"), f("documents", "Documents", "Table", options="Institute Admission Document"),
], naming="ADM-.#####", submittable=True, title_field="applicant_name",
    perm={SM: "rwcdes", ADMIN: "rwcdes", DIR: "rwes", PRIN: "rwes", COUN: "rwcse", ACC: "r"}))

# ---------- students & fees ----------
DEFS.append(dt("Institute Student", [
    f("student_name", "Full Name", "Data", reqd=1, in_list_view=1),
    f("gender", "Gender", "Select", options="\nMale\nFemale\nOther"),
    f("dob", "Date of Birth", "Date"),
    f("mobile", "Mobile", "Data", reqd=1, options="Phone", in_list_view=1),
    f("email", "Email", "Data", options="Email"),
    f("user", "Portal User", "Link", options="User", description="Links this student to a portal login", search_index=1),
    col(),
    f("status", "Status", "Select", options="Active\nOn Leave\nSuspended\nCompleted\nDropped", default="Active", in_list_view=1, in_standard_filter=1),
    f("academic_year", "Academic Year", "Link", options="Institute Academic Year"),
    f("admission", "Admission", "Link", options="Institute Admission", read_only=1, no_copy=1),
    f("admission_date", "Admission Date", "Date", default="Today"),
    sec("Course & Batch"),
    f("course", "Course", "Link", options="Institute Course", reqd=1, in_standard_filter=1),
    f("course_name", "Course Name", "Data", read_only=1, fetch_from="course.course_name", in_list_view=1),
    f("batch", "Batch", "Link", options="Institute Batch", reqd=1, in_standard_filter=1),
    f("batch_name", "Batch Name", "Data", read_only=1, fetch_from="batch.batch_name"),
    col(),
    *BRANCH_FIELDS(),
    sec("Personal"),
    f("place", "Location", "Data"),
    f("qualification", "Qualification", "Data"),
    f("address", "Address", "Small Text"),
    col(),
    f("guardian_name", "Guardian", "Data"),
    f("guardian_mobile", "Guardian Mobile", "Data", options="Phone"),
    f("guardian_user", "Parent Portal User", "Link", options="User", search_index=1),
    sec("Fees"),
    f("total_fee", "Total Fee", "Currency", read_only=1),
    f("discount", "Discount", "Currency", read_only=1),
    col(),
    f("paid", "Paid", "Currency", read_only=1),
    f("balance", "Balance", "Currency", read_only=1),
    f("fee_status", "Fee Status", "Select", options="Pending\nPartial\nPaid", read_only=1, in_standard_filter=1, in_list_view=1),
    sec("Performance"),
    f("attendance_percent", "Attendance %", "Percent", read_only=1, in_list_view=1),
    f("average_score", "Average Score %", "Percent", read_only=1),
], naming="format:STU{#####}", title_field="student_name", search_fields="student_name,mobile,course_name",
    perm={SM: "rwcdes", ADMIN: "rwcdes", DIR: "rwes", PRIN: "rwces", COUN: "rwce", ACC: "re", TRN: "r", PLC: "r", HR: "r", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Fee Payment", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1, in_standard_filter=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("course_name", "Course", "Data", read_only=1, fetch_from="student.course_name"),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="student.branch", search_index=1, in_standard_filter=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="student.company"),
    col(),
    f("payment_date", "Payment Date", "Date", reqd=1, default="Today", in_list_view=1),
    f("amount", "Amount", "Currency", reqd=1, in_list_view=1),
    f("mode", "Payment Mode", "Select", options="Cash\nUPI\nBank Transfer\nCard\nCheque", default="Cash", in_list_view=1),
    f("payment_type", "Type", "Select", options="Admission Payment\nInstallment\nAdvance Payment\nFull Payment", default="Installment"),
    sec("Reference"),
    f("reference_no", "Reference / Txn No", "Data"),
    f("gateway_order_id", "Gateway Order ID", "Data", read_only=1, no_copy=1, unique=0),
    f("remarks", "Remarks", "Small Text"),
    col(),
    f("balance_before", "Balance Before", "Currency", read_only=1),
    f("balance_after", "Balance After", "Currency", read_only=1),
    f("payment_entry", "ERPNext Payment Entry", "Link", options="Payment Entry", read_only=1, no_copy=1),
    f("amended_from", "Amended From", "Link", options="Institute Fee Payment", read_only=1, no_copy=1),
], naming="RCP-.#####", submittable=True, title_field="student_name",
    perm={SM: "rwcds", ADMIN: "rwcdse", DIR: "re", ACC: "rwcdse", COUN: "rc", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Refund", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1),
    f("payment", "Against Receipt", "Link", options="Institute Fee Payment", reqd=1, in_list_view=1),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="student.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="student.company"),
    col(),
    f("refund_date", "Refund Date", "Date", default="Today", reqd=1),
    f("amount", "Refund Amount", "Currency", reqd=1, in_list_view=1),
    f("reason", "Reason", "Small Text", reqd=1),
    f("amended_from", "Amended From", "Link", options="Institute Refund", read_only=1, no_copy=1),
], naming="RFD-.#####", submittable=True, perm={SM: "rwcds", ADMIN: "rwcdse", DIR: "re", ACC: "rwcse"}))

# ---------- operations ----------
DEFS.append(dt("Institute Inventory Item", [
    f("item_name", "Item", "Data", reqd=1, in_list_view=1),
    f("item_type", "Type", "Select", options="ASSET\nCONS", reqd=1, in_list_view=1, in_standard_filter=1),
    f("category", "Category", "Data", in_standard_filter=1, in_list_view=1),
    col(),
    f("stock", "In Stock", "Int", in_list_view=1),
    f("reorder_level", "Reorder Level", "Int"),
    f("unit_value", "Unit Value", "Currency"),
    f("branch", "Branch", "Link", options="Institute Branch", in_standard_filter=1, search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="branch.company"),
], naming="ITM-.#####", title_field="item_name", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "r", PRIN: "rwc", ACC: "r", HR: "rwc"}))

DEFS.append(dt("Institute Placement Employer", [
    f("employer_name", "Company", "Data", reqd=1, unique=1, in_list_view=1),
    f("industry", "Industry", "Data", in_list_view=1),
    f("contact_person", "Contact Person", "Data", in_list_view=1),
    f("phone", "Phone", "Data", options="Phone"),
    f("email", "Email", "Data", options="Email"),
    f("status", "Status", "Select", options="Active\nInactive", default="Active", in_list_view=1),
], naming="field:employer_name", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "r", PRIN: "r", PLC: "rwcd"}))

DEFS.append(dt("Institute Placement", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1, in_standard_filter=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("employer", "Employer", "Link", options="Institute Placement Employer", reqd=1, in_list_view=1, in_standard_filter=1),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="student.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="student.company"),
    col(),
    f("job_title", "Job Title", "Data"),
    f("stage", "Stage", "Select", options="Applied\nShortlisted\nInterview Scheduled\nOffer Received\nPlaced\nRejected",
      default="Applied", in_list_view=1, in_standard_filter=1),
    f("interview_date", "Interview Date", "Datetime"),
    f("package", "Package (per annum)", "Currency"),
    f("internship", "Is Internship", "Check"),
], naming="PLC-.#####", title_field="student_name", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "re", PRIN: "r", PLC: "rwcde"}))

DEFS.append(dt("Institute Certificate", [
    f("student", "Student", "Link", options="Institute Student", reqd=1, in_list_view=1, in_standard_filter=1),
    f("student_name", "Student Name", "Data", read_only=1, fetch_from="student.student_name", in_list_view=1),
    f("course_name", "Course", "Data", read_only=1, fetch_from="student.course_name", in_list_view=1),
    f("branch", "Branch", "Link", options="Institute Branch", read_only=1, fetch_from="student.branch", search_index=1),
    f("company", "Institute (Company)", "Link", options="Company", read_only=1, fetch_from="student.company"),
    col(),
    f("certificate_type", "Type", "Select", options="Course Completion\nTraining Completion\nParticipation\nAchievement", default="Course Completion", reqd=1),
    f("issue_date", "Issue Date", "Date", default="Today", reqd=1),
    f("status", "Status", "Select", options="Valid\nRevoked", default="Valid", in_list_view=1, in_standard_filter=1),
    f("verification_url", "Verification URL", "Data", read_only=1, options="URL"),
], naming="HSI-.YYYY.-.####", title_field="student_name",
    perm={SM: "rwcd", ADMIN: "rwcde", DIR: "rwe", PRIN: "rwce", STU: "r", PAR: "r"}))

DEFS.append(dt("Institute Communication Log", [
    f("channel", "Channel", "Select", options="WhatsApp\nSMS\nEmail\nIn-app", reqd=1, in_list_view=1, in_standard_filter=1),
    f("direction", "Direction", "Select", options="Outbound\nInbound", default="Outbound"),
    f("student", "Student", "Link", options="Institute Student", in_standard_filter=1),
    f("enquiry", "Enquiry", "Link", options="Institute Enquiry"),
    f("mobile", "Mobile / Email", "Data", in_list_view=1),
    f("branch", "Branch", "Link", options="Institute Branch", search_index=1),
    col(),
    f("status", "Status", "Select", options="Queued\nSent\nFailed\nProvider Not Configured", default="Queued", in_list_view=1, in_standard_filter=1),
    f("sent_on", "Sent On", "Datetime"),
    f("provider_response", "Provider Response", "Small Text", read_only=1),
    sec("Message"), f("message", "Message", "Text", reqd=1),
], naming="COM-.#####", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "r", PRIN: "rwc", COUN: "rwc", ACC: "rwc", TRN: "rc"}))

DEFS.append(dt("Institute Integration", [
    f("integration_name", "Integration", "Data", reqd=1, unique=1, in_list_view=1),
    f("category", "Category", "Select", options="Messaging\nPayments\nCalendar & Meetings\nLearning\nDevices\nAccounting", in_list_view=1),
    f("description", "Description", "Small Text"),
    col(),
    f("enabled", "Enabled", "Check", in_list_view=1),
    f("status", "Status", "Select", options="Not Configured\nConfigured - Untested\nTested OK\nError", default="Not Configured", in_list_view=1),
    f("last_tested", "Last Tested", "Datetime", read_only=1),
    f("config_notes", "Notes (no secrets here)", "Small Text",
      description="Store API keys in site_config.json / ERPNext integration settings, never in this field."),
], naming="field:integration_name", perm={SM: "rwcd", ADMIN: "rwcd", DIR: "r"}))


def snake(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def pascal(name):
    return "".join(w.capitalize() for w in re.split(r"[^A-Za-z0-9]+", name) if w)


def main():
    for d in DEFS:
        s = snake(d["name"])
        folder = os.path.join(ROOT, s)
        os.makedirs(folder, exist_ok=True)
        # drop layout breaks' hidden gaps: add field_order
        d["field_order"] = [x["fieldname"] for x in d["fields"]]
        with open(os.path.join(folder, f"{s}.json"), "w") as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        open(os.path.join(folder, "__init__.py"), "a").close()
        py = os.path.join(folder, f"{s}.py")
        if not os.path.exists(py):
            base = "Document"
            with open(py, "w") as fh:
                fh.write(f"import frappe\nfrom frappe.model.document import Document\n\n\n"
                         f"class {pascal(d['name'])}(Document):\n    pass\n")
    print(f"generated {len(DEFS)} doctypes")


if __name__ == "__main__":
    main()
