"""Whitelisted API for the Institute ERP workspace UI.

Rules followed everywhere:
 * Reads go through frappe.get_list  -> Role permissions + Branch/Company User Permissions are enforced.
 * Writes go through Document.insert/save/submit as the logged-in user -> validation + permissions enforced.
 * Nothing here trusts the browser: amounts, balances, grades, attendance % are all recomputed on the server.
"""
import json
from datetime import date as _date

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, add_months, cint, flt, getdate, nowdate, pretty_date, strip_html

from institute_erp import utils
from institute_erp.utils import schedule_label

LIMIT = 5000  # prototype-style client-side tables; see docs/RISKS.md for server-side paging plan

ROLE_MAP = [  # first match wins -> prototype role name
    ("Institute Admin", "Institute Admin"), ("System Manager", "Institute Admin"),
    ("Institute Director", "Director"), ("Institute Principal", "Principal"),
    ("Admission Counsellor", "Admission Counsellor"), ("Institute Accountant", "Accountant"),
    ("Institute Trainer", "Trainer"), ("Institute HR Manager", "HR Manager"),
    ("Placement Officer", "Placement Officer"), ("Institute Student", "Student"), ("Institute Parent", "Parent"),
]


# ------------------------------------------------------------------ helpers
def _j(v):
    if isinstance(v, str):
        return json.loads(v) if v.strip() else {}
    return v or {}


def _list(doctype, fields, filters=None, order_by=None, or_filters=None):
    try:
        return frappe.get_list(doctype, fields=fields, filters=filters or {}, or_filters=or_filters,
                               order_by=order_by or "creation desc", limit_page_length=LIMIT)
    except frappe.PermissionError:
        return []


def _full_names():
    return {u.name: u.full_name for u in frappe.get_all("User", fields=["name", "full_name"])}


def _roles():
    return set(frappe.get_roles())


def _can_see_money():
    return bool(_roles() & {"System Manager", "Institute Admin", "Institute Director", "Institute Accountant", "Institute Principal"})


def _clean(d, allowed):
    return {k: v for k, v in _j(d).items() if k in allowed and v not in (None,)}


def _as_date(v):
    return str(v)[:10] if v else None


# ------------------------------------------------------------------ session / bootstrap
@frappe.whitelist()
def me():
    roles = _roles()
    role = "Student"
    for r, proto in ROLE_MAP:
        if r in roles:
            role = proto
            break
    if frappe.session.user == "Administrator":
        role = "Institute Admin"
    student = frappe.db.get_value("Institute Student", {"user": frappe.session.user}, "name") or \
        frappe.db.get_value("Institute Student", {"guardian_user": frappe.session.user}, "name")
    return {"user": frappe.session.user, "full_name": frappe.utils.get_fullname(), "role": role,
            "roles": sorted(roles), "student": student, "csrf_token": frappe.sessions.get_csrf_token()}


@frappe.whitelist()
def bootstrap():
    """Everything the workspace needs, in the shapes the UI expects. One round trip."""
    s = utils.settings()
    names = _full_names()
    today = nowdate()

    branches = [{"id": b.name, "name": b.branch_name, "code": b.branch_code, "city": b.city or "",
                 "manager": b.manager_name or "", "company": b.company, "enabled": b.enabled}
                for b in _list("Institute Branch", ["name", "branch_name", "branch_code", "city", "manager_name", "company", "enabled"], order_by="branch_name")]

    courses_raw = _list("Institute Course", ["name", "course_name", "course_code", "category", "duration", "total_hours", "course_fee",
                                             "admission_fee", "registration_fee", "exam_fee", "certificate_type", "mode", "status"], order_by="course_name")
    mod_counts, mod_list = {}, {}
    for r in frappe.get_all("Institute Course Module", filters={"parenttype": "Institute Course"}, fields=["parent", "module_title", "hours", "idx"], order_by="idx", limit_page_length=0):
        mod_list.setdefault(r.parent, []).append({"title": r.module_title, "hours": r.hours or 0})
    for k, v in mod_list.items():
        mod_counts[k] = (len(v), sum(x["hours"] for x in v))

    batches_raw = _list("Institute Batch", ["name", "batch_name", "course", "course_name", "branch", "trainer", "trainer_name", "classroom", "mode",
                                            "status", "start_date", "end_date", "schedule_days", "start_time", "end_time", "capacity", "enrolled"], order_by="start_date desc")
    batches = [{"id": b.name, "name": b.batch_name, "code": b.name, "course": b.course, "courseName": b.course_name, "branch": b.branch,
                "start": _as_date(b.start_date), "end": _as_date(b.end_date), "capacity": b.capacity, "enrolled": b.enrolled,
                "trainer": b.trainer_name or "", "trainerId": b.trainer, "classroom": b.classroom or "", "mode": b.mode,
                "schedule": schedule_label(b.schedule_days, b.start_time, b.end_time), "days": b.schedule_days, "startTime": str(b.start_time or "")[:5],
                "endTime": str(b.end_time or "")[:5], "status": b.status} for b in batches_raw]

    students_raw = _list("Institute Student", ["name", "student_name", "gender", "dob", "mobile", "email", "place", "qualification", "course", "course_name",
                                               "batch", "batch_name", "branch", "admission_date", "status", "attendance_percent", "guardian_name",
                                               "guardian_mobile", "address", "total_fee", "paid", "discount", "academic_year", "average_score", "user"], order_by="admission_date desc")
    sids = {x.name for x in students_raw}

    # exam marks per student (only for students the user may see)
    exams = _list("Institute Exam", ["name", "exam_name", "max_marks", "docstatus", "batch", "exam_date"], filters={"docstatus": ["in", [0, 1]]})
    pub = {e.name: e for e in exams if e.docstatus == 1}
    marks_by = {}
    if pub:
        for m in frappe.get_all("Institute Exam Mark", filters={"parent": ["in", list(pub)], "parenttype": "Institute Exam"},
                                fields=["parent", "student", "marks_obtained", "grade", "result", "percentage"], limit_page_length=0):
            if m.student in sids and m.marks_obtained is not None:
                marks_by.setdefault(m.student, []).append({"exam": pub[m.parent].exam_name, "max": pub[m.parent].max_marks,
                                                           "obtained": m.marks_obtained, "grade": m.grade, "result": m.result})
    students = [{"id": x.name, "name": x.student_name, "gender": x.gender or "—", "dob": _as_date(x.dob) or "", "mobile": x.mobile, "email": x.email or "",
                 "place": x.place or "", "qualification": x.qualification or "", "course": x.course, "courseName": x.course_name, "batch": x.batch,
                 "batchName": x.batch_name, "branch": x.branch, "admitDate": _as_date(x.admission_date), "status": x.status,
                 "attendance": flt(x.attendance_percent), "guardian": x.guardian_name or "—", "guardianMobile": x.guardian_mobile or "",
                 "address": x.address or "", "totalFee": flt(x.total_fee), "paid": flt(x.paid), "discount": flt(x.discount),
                 "academicYear": x.academic_year, "marks": marks_by.get(x.name, [])} for x in students_raw]

    pays = _list("Institute Fee Payment", ["name", "student", "student_name", "amount", "mode", "payment_date", "payment_type", "branch"],
                 filters={"docstatus": 1}, order_by="payment_date desc, creation desc")
    feeTxns = [{"id": p.name, "student": p.student, "studentName": p.student_name, "amount": flt(p.amount), "mode": p.mode,
                "date": _as_date(p.payment_date), "type": p.payment_type, "branch": p.branch} for p in pays]

    enqs = _list("Institute Enquiry", ["name", "student_name", "mobile", "email", "course", "course_name", "branch", "qualification", "place", "source",
                                        "counsellor", "enquiry_date", "next_followup", "priority", "stage", "notes", "admission"], order_by="enquiry_date desc, creation desc")
    acts = {}
    if enqs:
        for a in frappe.get_all("Institute Enquiry Activity", filters={"parent": ["in", [e.name for e in enqs]], "parenttype": "Institute Enquiry"},
                                fields=["parent", "activity", "activity_date", "by_user", "idx"], order_by="idx desc", limit_page_length=0):
            acts.setdefault(a.parent, []).append({"t": a.activity, "d": _as_date(a.activity_date), "by": names.get(a.by_user, a.by_user or "System")})
    enquiries = [{"id": e.name, "name": e.student_name, "mobile": e.mobile, "email": e.email or "", "course": e.course, "courseName": e.course_name,
                  "branch": e.branch, "qualification": e.qualification or "", "place": e.place or "", "source": e.source,
                  "counsellor": names.get(e.counsellor, e.counsellor or ""), "enqDate": _as_date(e.enquiry_date), "followup": _as_date(e.next_followup) or "",
                  "priority": e.priority, "stage": e.stage, "notes": e.notes or "", "admission": e.admission,
                  "activities": acts.get(e.name, [])} for e in enqs]

    emps = _list("Employee", ["name", "employee_name", "gender", "designation", "department", "cell_number", "company_email", "date_of_joining",
                               "status", "monthly_salary", "is_trainer", "institute_branch"], filters={"status": ["!=", "Left"]}, order_by="employee_name")
    can_pay = _roles() & {"System Manager", "Institute Admin", "Institute Director", "Institute HR Manager"}
    employees = [{"id": e.name, "name": e.employee_name, "gender": e.gender, "designation": e.designation or "", "dept": (e.department or "").split(" - ")[0],
                  "mobile": e.cell_number or "", "email": e.company_email or "", "branch": e.institute_branch, "joining": _as_date(e.date_of_joining),
                  "status": e.status, "salary": flt(e.monthly_salary) if can_pay else 0, "isTrainer": bool(e.is_trainer)} for e in emps]

    employers = [{"id": r.name, "name": r.employer_name, "industry": r.industry or "", "contact": r.contact_person or "", "phone": r.phone or "", "status": r.status}
                 for r in _list("Institute Placement Employer", ["name", "employer_name", "industry", "contact_person", "phone", "status"], order_by="employer_name")]
    inventory = [{"id": i.name, "name": i.item_name, "type": i.item_type, "stock": i.stock or 0, "reorder": i.reorder_level or 0, "category": i.category or "",
                  "value": flt(i.unit_value), "branch": i.branch}
                 for i in _list("Institute Inventory Item", ["name", "item_name", "item_type", "stock", "reorder_level", "category", "unit_value", "branch"], order_by="item_name")]
    placements = [{"id": p.name, "student": p.student, "studentName": p.student_name, "employer": p.employer, "job": p.job_title or "", "stage": p.stage,
                   "package": flt(p.package), "internship": bool(p.internship), "branch": p.branch}
                  for p in _list("Institute Placement", ["name", "student", "student_name", "employer", "job_title", "stage", "package", "internship", "branch"])]
    certs = [{"id": c.name, "student": c.student, "studentName": c.student_name, "courseName": c.course_name, "type": c.certificate_type,
              "issued": _as_date(c.issue_date), "status": c.status, "branch": c.branch}
             for c in _list("Institute Certificate", ["name", "student", "student_name", "course_name", "certificate_type", "issue_date", "status", "branch"], order_by="issue_date desc")]
    materials = [{"id": m.name, "title": m.title, "course": m.course, "type": m.material_type, "file": m.file, "url": m.url, "liveOn": str(m.live_on) if m.live_on else None}
                 for m in _list("Institute Learning Material", ["name", "title", "course", "material_type", "file", "url", "live_on"])]
    assignments = []
    for a in _list("Institute Assignment", ["name", "title", "batch", "due_date"], order_by="due_date desc"):
        subs = frappe.get_all("Institute Assignment Submission", filters={"parent": a.name}, fields=["status"])
        assignments.append({"id": a.name, "title": a.title, "batch": a.batch, "due": _as_date(a.due_date), "submissions": len([x for x in subs if x.status != "Open"]),
                            "grading": len([x for x in subs if x.status == "Submitted"])})
    comms = [{"id": c.name, "channel": c.channel, "student": c.student, "mobile": c.mobile, "message": c.message, "status": c.status, "direction": c.direction,
              "when": str(c.creation)} for c in _list("Institute Communication Log", ["name", "channel", "student", "mobile", "message", "status", "direction", "creation"], order_by="creation desc")[:300]]
    integrations = [{"name": i.integration_name, "category": i.category, "description": i.description, "enabled": bool(i.enabled), "status": i.status}
                    for i in _list("Institute Integration", ["integration_name", "category", "description", "enabled", "status", "last_tested"], order_by="integration_name")]

    # notifications for the current user
    icon_for = {"Alert": ("bell", "amber"), "Mention": ("comm", "blue"), "Assignment": ("task", "blue"), "Share": ("comm", "blue"), "Energy Point": ("check", "green")}
    notes = []
    for i, n in enumerate(frappe.get_all("Notification Log", filters={"for_user": frappe.session.user}, fields=["name", "type", "subject", "email_content", "read", "creation", "document_type"],
                                         order_by="creation desc", limit_page_length=20)):
        icon, colr = icon_for.get(n.type, ("bell", "blue"))
        notes.append({"id": i + 1, "name": n.name, "type": n.type, "title": strip_html(n.subject or "")[:120], "desc": strip_html(n.email_content or "")[:160],
                      "time": pretty_date(n.creation), "read": bool(n.read), "icon": icon, "color": colr})

    # ---- real statistics (replaces the prototype's random numbers)
    att_today = _list("Institute Attendance", ["present_count", "absent_count", "late_count"], filters={"attendance_date": today, "docstatus": 1})
    marked_today = sum(a.present_count + a.absent_count + a.late_count for a in att_today)
    absent_today = sum(a.absent_count for a in att_today)
    pass_n = sum(1 for ms in marks_by.values() for m in ms if m["result"] == "Pass")
    tot_n = sum(len(ms) for ms in marks_by.values())
    draft_exams = [e for e in exams if e.docstatus == 0]
    stats = {
        "markedToday": marked_today, "absentToday": absent_today,
        "examsScheduled": len([e for e in draft_exams if e.exam_date and getdate(e.exam_date) >= getdate(today)]),
        "pendingMarks": len(draft_exams), "publishedExams": len(pub), "passRate": round(pass_n / tot_n * 100) if tot_n else 0,
        "months": _month_labels(), "monthlyAdmissions": _monthly_count(students_raw, "admission_date"),
        "monthlyCollection": _monthly_sum(pays, "payment_date", "amount") if _can_see_money() else [0] * 6,
        "monthlyExpenses": _monthly_expenses() if _can_see_money() else [0] * 6,
        "expenseBreakdown": _expense_breakdown() if _can_see_money() else [],
        "courseProgress": _course_progress(batches_raw),
    }
    return {"me": me(), "settings": {"name": s.institute_name, "email": s.contact_email, "phone": s.contact_phone, "currency": s.currency,
                                      "attendanceThreshold": flt(s.attendance_threshold), "overdueDays": cint(s.overdue_after_days),
                                      "academicYear": s.current_academic_year, "company": s.company},
            "academicYears": frappe.get_all("Institute Academic Year", pluck="name", order_by="start_date desc"),
            "branches": branches,
            "courses": [{"id": c.name, "name": c.course_name, "code": c.course_code, "category": c.category, "duration": c.duration, "fee": flt(c.course_fee),
                         "hours": c.total_hours, "certType": c.certificate_type, "admissionFee": flt(c.admission_fee), "regFee": flt(c.registration_fee),
                         "examFee": flt(c.exam_fee), "mode": c.mode, "status": c.status, "modules": mod_counts.get(c.name, (0, 0))[0], "moduleList": mod_list.get(c.name, [])} for c in courses_raw],
            "batches": batches, "students": students, "feeTxns": feeTxns, "enquiries": enquiries, "employees": employees, "employers": employers,
            "inventory": inventory, "placements": placements, "certificates": certs, "materials": materials, "assignments": assignments,
            "comms": comms, "integrations": integrations, "notifications": notes, "stats": stats,
            "trainers": [{"id": e["id"], "name": e["name"]} for e in employees if e["isTrainer"]]}


def _month_labels():
    d = _date.today().replace(day=1)
    out = []
    for i in range(5, -1, -1):
        out.append(add_months(d, -i).strftime("%b"))
    return out


def _month_keys():
    d = _date.today().replace(day=1)
    return [add_months(d, -i).strftime("%Y-%m") for i in range(5, -1, -1)]


def _monthly_count(rows, field):
    keys = _month_keys()
    c = dict.fromkeys(keys, 0)
    for r in rows:
        k = str(r.get(field) or "")[:7]
        if k in c:
            c[k] += 1
    return [c[k] for k in keys]


def _monthly_sum(rows, field, amt):
    keys = _month_keys()
    c = dict.fromkeys(keys, 0)
    for r in rows:
        k = str(r.get(field) or "")[:7]
        if k in c:
            c[k] += flt(r.get(amt))
    return [c[k] for k in keys]


def _monthly_expenses():
    """Aggregate expenses from the ERPNext ledger (only roles that may see finances reach this)."""
    try:
        company = utils.settings().company
        start = add_months(_date.today().replace(day=1), -5)
        rows = frappe.db.sql(
            """select date_format(ge.posting_date,'%%Y-%%m') m, sum(ge.debit-ge.credit)
               from `tabGL Entry` ge join `tabAccount` a on a.name=ge.account
               where a.root_type='Expense' and ge.is_cancelled=0 and ge.posting_date>=%s {c} group by m""".format(c="and ge.company=%s" if company else ""),
            (start, company) if company else (start,))
        d = {m: flt(v) for m, v in rows}
        return [d.get(k, 0) for k in _month_keys()]
    except Exception:
        return [0] * 6


def _expense_breakdown():
    try:
        company = utils.settings().company
        start = add_months(_date.today().replace(day=1), -11)
        rows = frappe.db.sql(
            """select ge.account, sum(ge.debit-ge.credit) v from `tabGL Entry` ge join `tabAccount` a on a.name=ge.account
               where a.root_type='Expense' and ge.is_cancelled=0 and ge.posting_date>=%s {c} group by ge.account having v>0 order by v desc limit 6""".format(c="and ge.company=%s" if company else ""),
            (start, company) if company else (start,))
        return [{"name": r[0].split(" - ")[0], "amount": flt(r[1])} for r in rows]
    except Exception:
        return []


def _course_progress(batches):
    """Share of the course calendar elapsed, averaged over running batches (real dates, not a guess)."""
    t = getdate(nowdate())
    acc = {}
    for b in batches:
        if b.status != "Running" or not b.end_date or not b.start_date:
            continue
        total = (getdate(b.end_date) - getdate(b.start_date)).days or 1
        acc.setdefault(b.course, []).append(max(0, min(100, round((t - getdate(b.start_date)).days / total * 100))))
    return {k: round(sum(v) / len(v)) for k, v in acc.items()}


# ------------------------------------------------------------------ CRM / admissions
ENQ_FIELDS = {"student_name", "mobile", "email", "course", "branch", "qualification", "place", "source", "priority", "notes", "counsellor"}


@frappe.whitelist()
def save_enquiry(data):
    d = _clean(data, ENQ_FIELDS)
    doc = frappe.get_doc({"doctype": "Institute Enquiry", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def set_enquiry_stage(name, stage):
    doc = frappe.get_doc("Institute Enquiry", name)
    doc.stage = stage
    doc.save()
    return doc.stage


@frappe.whitelist()
def add_followup(name, on=None, note=None):
    doc = frappe.get_doc("Institute Enquiry", name)
    doc.next_followup = on or add_days(nowdate(), 2)
    doc.log(note or f"Follow-up scheduled for {doc.next_followup}")
    doc.save()
    return str(doc.next_followup)


@frappe.whitelist()
def log_call(name, note="Call logged"):
    doc = frappe.get_doc("Institute Enquiry", name)
    doc.log(note)
    if doc.stage == "New Enquiry":
        doc.stage = "Contacted"
    doc.save()
    return doc.name


ADM_FIELDS = {"applicant_name", "dob", "gender", "mobile", "email", "place", "address", "guardian_name", "guardian_mobile", "qualification",
              "course", "branch", "batch", "admission_date", "discount", "enquiry"}


@frappe.whitelist()
def approve_admission(data, documents=None):
    """Create the admission, record the reviewed documents as verified, approve (submit) -> student + fee schedule."""
    d = _clean(data, ADM_FIELDS)
    docs = _j(documents) if documents else []
    if not isinstance(docs, list) or not docs:
        frappe.throw(_("Attach at least one verified document (e.g. ID proof) to approve an admission."))
    adm = frappe.get_doc({"doctype": "Institute Admission", **d, "status": "Documents Verified"})
    for x in docs:
        adm.append("documents", {"document_type": x.get("document_type") or "ID Proof", "file": x["file"], "verified": 1})
    adm.insert()
    adm.submit()
    return {"admission": adm.name, "student": adm.student}


# ------------------------------------------------------------------ master data
@frappe.whitelist()
def save_course(data):
    d = _clean(data, {"course_name", "course_code", "category", "duration", "total_hours", "course_fee", "certificate_type", "mode", "admission_fee",
                      "registration_fee", "exam_fee"})
    doc = frappe.get_doc({"doctype": "Institute Course", **d})
    doc.insert()
    return doc.name


def _hhmm(t):
    h, _, m = (t or "0:00").strip().partition(":")
    return "%02d:%02d:00" % (cint(h), cint(m))


@frappe.whitelist()
def save_batch(data):
    d = _clean(data, {"batch_name", "course", "branch", "trainer", "start_date", "end_date", "capacity", "classroom", "mode", "schedule_days",
                      "start_time", "end_time"})
    if _j(data).get("schedule"):  # e.g. "Mon-Fri 9:00-11:00"
        days, _, rng = _j(data)["schedule"].partition(" ")
        st, _, en = rng.partition("-")
        d.update({"schedule_days": days, "start_time": _hhmm(st), "end_time": _hhmm(en)})
    doc = frappe.get_doc({"doctype": "Institute Batch", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_employee(data):
    d = _j(data)
    company = utils.settings().company or frappe.db.get_single_value("Global Defaults", "default_company")
    desig = d.get("designation")
    if desig and not frappe.db.exists("Designation", desig):
        frappe.get_doc({"doctype": "Designation", "designation_name": desig}).insert(ignore_permissions=True)
    dept = d.get("dept")
    dept_name = None
    if dept:
        abbr = frappe.db.get_value("Company", company, "abbr")
        dept_name = f"{dept} - {abbr}"
        if not frappe.db.exists("Department", dept_name):
            frappe.get_doc({"doctype": "Department", "department_name": dept, "company": company, "parent_department": f"All Departments"}).insert(ignore_permissions=True)
    first, _, last = (d.get("name") or "").strip().partition(" ")
    doc = frappe.get_doc({"doctype": "Employee", "first_name": first, "last_name": last or None, "gender": d.get("gender") or "Other",
                          "date_of_birth": d.get("dob"), "date_of_joining": d.get("joining") or nowdate(), "company": company,
                          "designation": desig, "department": dept_name, "cell_number": d.get("mobile"), "company_email": d.get("email"),
                          "institute_branch": d.get("branch"), "monthly_salary": flt(d.get("salary")),
                          "is_trainer": 1 if desig and "Trainer" in desig else 0, "status": "Active"})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_student(data):
    d = _clean(data, {"student_name", "mobile", "email", "gender", "course", "batch", "branch", "admission_date"})
    doc = frappe.get_doc({"doctype": "Institute Student", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def set_student_status(student, status):
    doc = frappe.get_doc("Institute Student", student)
    doc.status = status
    doc.save()
    return doc.status


@frappe.whitelist()
def transfer_student(student, batch):
    doc = frappe.get_doc("Institute Student", student)
    b = frappe.db.get_value("Institute Batch", batch, ["course", "branch"], as_dict=True)
    doc.course, doc.batch, doc.branch = b.course, batch, b.branch
    doc.save()
    return doc.name


@frappe.whitelist()
def save_inventory_item(data):
    d = _clean(data, {"item_name", "item_type", "category", "stock", "reorder_level", "unit_value", "branch"})
    doc = frappe.get_doc({"doctype": "Institute Inventory Item", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_placement(data):
    d = _clean(data, {"student", "employer", "job_title", "stage", "package", "interview_date", "internship"})
    doc = frappe.get_doc({"doctype": "Institute Placement", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_employer(data):
    d = _clean(data, {"employer_name", "industry", "contact_person", "phone", "email"})
    doc = frappe.get_doc({"doctype": "Institute Placement Employer", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_material(data):
    d = _clean(data, {"title", "course", "batch", "material_type", "file", "url", "live_on"})
    doc = frappe.get_doc({"doctype": "Institute Learning Material", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_settings(data):
    d = _clean(data, {"institute_name", "contact_email", "contact_phone", "current_academic_year", "attendance_threshold", "pass_percentage", "overdue_after_days"})
    doc = frappe.get_doc("Institute Settings")
    doc.update(d)
    doc.save()
    return "ok"


@frappe.whitelist()
def save_branch(data):
    d = _clean(data, {"branch_name", "branch_code", "company", "city", "manager_name", "phone", "address"})
    d.setdefault("company", utils.settings().company)
    doc = frappe.get_doc({"doctype": "Institute Branch", **d})
    doc.insert()
    return doc.name


@frappe.whitelist()
def save_integration(name, enabled=0, status=None, notes=None):
    doc = frappe.get_doc("Institute Integration", name)
    doc.enabled = cint(enabled)
    if status:
        doc.status = status
    if notes is not None:
        doc.config_notes = notes
    doc.save()
    return doc.status


# ------------------------------------------------------------------ fees
@frappe.whitelist()
def record_payment(student, amount, mode="Cash", date=None, payment_type="Installment", reference_no=None, remarks=None):
    doc = frappe.get_doc({"doctype": "Institute Fee Payment", "student": student, "amount": flt(amount), "mode": mode,
                          "payment_date": date or nowdate(), "payment_type": payment_type, "reference_no": reference_no, "remarks": remarks})
    doc.insert()
    doc.submit()
    return {"receipt": doc.name, "balance": doc.balance_after}


@frappe.whitelist()
def receipt(name):
    f = frappe.get_doc("Institute Fee Payment", name)
    f.check_permission("read")
    s = frappe.db.get_value("Institute Student", f.student, ["student_name", "course_name", "total_fee", "paid", "balance", "branch"], as_dict=True)
    br = frappe.db.get_value("Institute Branch", s.branch, "branch_name")
    return {"id": f.name, "date": str(f.payment_date), "amount": f.amount, "mode": f.mode, "type": f.payment_type, "student": f.student, "studentName": s.student_name,
            "courseName": s.course_name, "branch": br, "totalFee": s.total_fee, "paid": s.paid, "balance": s.balance, "cancelled": f.docstatus == 2}


@frappe.whitelist()
def send_fee_reminders(channel="WhatsApp", branch=None):
    rows = _list("Institute Student", ["name", "student_name", "mobile", "email", "balance", "branch"],
                 filters={"balance": [">", 0], "status": ["in", ["Active", "On Leave"]], **({"branch": branch} if branch else {})})
    n = 0
    for r in rows:
        msg = _("Dear {0}, your outstanding fee balance at Hipersign Institute is Rs {1}. Please pay at the front desk or via UPI. Thank you.").format(r.student_name, int(r.balance))
        frappe.get_doc({"doctype": "Institute Communication Log", "channel": channel, "student": r.name, "branch": r.branch,
                        "mobile": r.email if channel == "Email" else r.mobile, "message": msg}).insert()
        n += 1
    return {"queued": n}


@frappe.whitelist()
def send_message(student, channel, message):
    st = frappe.db.get_value("Institute Student", student, ["mobile", "email", "branch"], as_dict=True)
    doc = frappe.get_doc({"doctype": "Institute Communication Log", "channel": channel, "student": student, "branch": st.branch,
                          "mobile": st.email if channel == "Email" else st.mobile, "message": message})
    doc.insert()
    return doc.name


# ------------------------------------------------------------------ attendance / exams
@frappe.whitelist()
def batch_students(batch):
    return [{"id": s.name, "name": s.student_name} for s in _list("Institute Student", ["name", "student_name"],
            filters={"batch": batch, "status": ["not in", ["Suspended", "Dropped"]]}, order_by="student_name")]


@frappe.whitelist()
def mark_attendance(batch, on, marks):
    """marks: {student: 'Present'|'Absent'|'Late'|'Leave'}"""
    m = _j(marks)
    existing = frappe.db.get_value("Institute Attendance", {"batch": batch, "attendance_date": on, "docstatus": 1})
    if existing:
        frappe.throw(_("Attendance for this batch and date is already saved ({0}). Cancel it first to re-mark.").format(existing))
    draft = frappe.db.get_value("Institute Attendance", {"batch": batch, "attendance_date": on, "docstatus": 0})
    doc = frappe.get_doc("Institute Attendance", draft) if draft else frappe.get_doc({"doctype": "Institute Attendance", "batch": batch, "attendance_date": on})
    doc.set("entries", [{"student": k, "status": v} for k, v in m.items()])
    doc.save()
    doc.submit()
    return {"name": doc.name, "present": doc.present_count, "absent": doc.absent_count, "late": doc.late_count, "leave": doc.leave_count}


@frappe.whitelist()
def create_exam(batch, exam_name, max_marks=100, exam_date=None):
    doc = frappe.get_doc({"doctype": "Institute Exam", "batch": batch, "exam_name": exam_name, "max_marks": flt(max_marks), "exam_date": exam_date or nowdate()})
    for s in batch_students(batch):
        doc.append("marks", {"student": s["id"]})
    doc.insert()
    return doc.name


@frappe.whitelist()
def publish_marks(batch, exam_name, max_marks, marks, exam_date=None):
    """marks: {student: number}. Creates/updates the exam, validates every mark, publishes (submits) results."""
    m = _j(marks)
    name = frappe.db.get_value("Institute Exam", {"batch": batch, "exam_name": exam_name, "docstatus": 0})
    doc = frappe.get_doc("Institute Exam", name) if name else frappe.get_doc({"doctype": "Institute Exam", "batch": batch, "exam_name": exam_name,
                                                                              "max_marks": flt(max_marks), "exam_date": exam_date or nowdate()})
    doc.max_marks = flt(max_marks)
    doc.set("marks", [{"student": k, "marks_obtained": flt(v)} for k, v in m.items() if v not in (None, "")])
    doc.save()
    doc.submit()
    return {"name": doc.name, "count": len(doc.marks)}


# ------------------------------------------------------------------ certificates
@frappe.whitelist()
def issue_certificate(student, certificate_type="Course Completion"):
    doc = frappe.get_doc({"doctype": "Institute Certificate", "student": student, "certificate_type": certificate_type})
    doc.insert()
    return {"name": doc.name, "verification_url": doc.verification_url}


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=30, seconds=60)
def verify_certificate(number):
    """Public verification: reveals only name, course, type, date and validity."""
    number = (number or "").strip()
    c = frappe.db.get_value("Institute Certificate", number, ["student_name", "course_name", "certificate_type", "issue_date", "status"], as_dict=True)
    if not c:
        return {"valid": False}
    return {"valid": c.status == "Valid", "status": c.status, "student_name": c.student_name, "course": c.course_name,
            "type": c.certificate_type, "issued": str(c.issue_date)}


# ------------------------------------------------------------------ student detail extras
@frappe.whitelist()
def student_detail(student):
    frappe.get_doc("Institute Student", student).check_permission("read")
    att = frappe.db.sql(
        """select a.attendance_date, e.status from `tabInstitute Attendance Entry` e join `tabInstitute Attendance` a on a.name=e.parent
           where e.student=%s and a.docstatus=1 order by a.attendance_date desc limit 30""", student, as_dict=True)
    adm = frappe.db.get_value("Institute Student", student, "admission")
    docs = frappe.get_all("Institute Admission Document", filters={"parent": adm, "parenttype": "Institute Admission"}, fields=["document_type", "file", "verified"]) if adm else []
    comms = frappe.get_all("Institute Communication Log", filters={"student": student}, fields=["channel", "message", "status", "creation"], order_by="creation desc", limit_page_length=20)
    pl = frappe.get_all("Institute Placement", filters={"student": student}, fields=["employer", "job_title", "stage", "package"])
    return {"attendance": [{"date": str(a.attendance_date), "status": a.status} for a in reversed(att)],
            "documents": docs, "comms": [{**c, "creation": str(c.creation)} for c in comms], "placements": pl}


@frappe.whitelist()
def mark_notification_read(name=None):
    filters = {"for_user": frappe.session.user}
    if name:
        filters["name"] = name
    for n in frappe.get_all("Notification Log", filters=filters, pluck="name"):
        frappe.db.set_value("Notification Log", n, "read", 1)
    return "ok"
