#!/usr/bin/env python3
"""Generates Query Reports, Print Formats and the Workspace JSON."""
import json, os
B = os.path.join(os.path.dirname(__file__), "..", "institute_erp", "institute_erp")
ROLES = ["System Manager", "Institute Admin", "Institute Director"]

REPORTS = {
 "Outstanding Fees": ("Institute Student", ROLES + ["Institute Accountant", "Institute Principal"],
  "select s.name as `Student:Link/Institute Student:110`, s.student_name as `Name::170`, s.course_name as `Course::200`, s.branch as `Branch:Link/Institute Branch:110`, "
  "s.total_fee as `Total:Currency:110`, s.paid as `Paid:Currency:110`, s.balance as `Outstanding:Currency:120`, s.admission_date as `Admitted:Date:100`, "
  "datediff(curdate(), s.admission_date) as `Days Since Admission:Int:90`, s.mobile as `Mobile::120` "
  "from `tabInstitute Student` s where s.balance > 0 and s.status in ('Active','On Leave') order by s.balance desc"),
 "Collection Summary": ("Institute Fee Payment", ROLES + ["Institute Accountant"],
  "select date_format(p.payment_date,'%Y-%m') as `Month::90`, p.branch as `Branch:Link/Institute Branch:120`, p.mode as `Mode::110`, count(*) as `Receipts:Int:90`, "
  "sum(p.amount) as `Collected:Currency:130` from `tabInstitute Fee Payment` p where p.docstatus=1 group by 1,2,3 order by 1 desc,2"),
 "Admission Conversion": ("Institute Enquiry", ROLES + ["Institute Principal", "Admission Counsellor"],
  "select e.source as `Source::130`, count(*) as `Enquiries:Int:100`, sum(e.stage='Admitted') as `Admitted:Int:100`, "
  "round(sum(e.stage='Admitted')/count(*)*100,1) as `Conversion %:Percent:110` from `tabInstitute Enquiry` e group by e.source order by 2 desc"),
 "Counsellor Performance": ("Institute Enquiry", ROLES + ["Institute Principal"],
  "select e.counsellor as `Counsellor:Link/User:200`, count(*) as `Enquiries:Int:100`, sum(e.stage='Admitted') as `Admitted:Int:100`, "
  "round(sum(e.stage='Admitted')/count(*)*100,1) as `Conversion %:Percent:110` from `tabInstitute Enquiry` e group by e.counsellor order by 3 desc"),
 "Course Popularity": ("Institute Student", ROLES + ["Institute Principal"],
  "select s.course_name as `Course::240`, count(*) as `Students:Int:90`, sum(s.status='Active') as `Active:Int:80`, sum(s.total_fee) as `Billed:Currency:120`, "
  "sum(s.paid) as `Collected:Currency:120` from `tabInstitute Student` s group by s.course_name order by 2 desc"),
 "Attendance Shortage": ("Institute Student", ROLES + ["Institute Principal", "Institute Trainer"],
  "select s.name as `Student:Link/Institute Student:110`, s.student_name as `Name::170`, s.batch as `Batch:Link/Institute Batch:130`, s.branch as `Branch:Link/Institute Branch:110`, "
  "s.attendance_percent as `Attendance %:Percent:110` from `tabInstitute Student` s where s.status='Active' and s.attendance_percent < "
  "(select coalesce(nullif(value,''),75) from tabSingles where doctype='Institute Settings' and field='attendance_threshold') order by 5"),
 "Branch Comparison": ("Institute Student", ROLES + ["Institute Principal"],
  "select s.branch as `Branch:Link/Institute Branch:140`, count(*) as `Students:Int:90`, sum(s.total_fee) as `Billed:Currency:120`, sum(s.paid) as `Collected:Currency:120`, "
  "sum(s.balance) as `Outstanding:Currency:120`, round(avg(s.attendance_percent),1) as `Avg Attendance %:Percent:120` from `tabInstitute Student` s group by s.branch"),
 "Placement Outcomes": ("Institute Placement", ROLES + ["Placement Officer", "Institute Principal"],
  "select p.employer as `Employer:Link/Institute Placement Employer:200`, count(*) as `Applications:Int:100`, sum(p.stage='Placed') as `Placed:Int:80`, "
  "avg(case when p.stage='Placed' then p.package end) as `Avg Package:Currency:120` from `tabInstitute Placement` p group by p.employer order by 3 desc"),
}

def snake(n): return n.lower().replace(" ", "_")

for name, (ref, roles, q) in REPORTS.items():
    d = os.path.join(B, "report", snake(name)); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "__init__.py"), "a").close()
    json.dump({"doctype": "Report", "name": name, "report_name": name, "ref_doctype": ref, "report_type": "Query Report", "is_standard": "Yes",
               "module": "Institute ERP", "query": q, "roles": [{"role": r} for r in roles]},
              open(os.path.join(d, snake(name) + ".json"), "w"), indent=1)
open(os.path.join(B, "report", "__init__.py"), "a").close()

RECEIPT = """<div style="font-family:Inter,Arial,sans-serif;max-width:640px;margin:auto;border:1px solid #ddd;border-radius:10px;padding:24px">
<div style="display:flex;justify-content:space-between;border-bottom:2px solid #1E1B4B;padding-bottom:12px;margin-bottom:14px">
<div><div style="font-size:18px;font-weight:800">{{ frappe.db.get_single_value('Institute Settings','institute_name') }}</div>
<div style="color:#6B6B86;font-size:12px">{{ frappe.db.get_value('Institute Branch', doc.branch, 'branch_name') }}</div></div>
<div style="text-align:right"><b>RECEIPT</b><div style="font-size:12px;color:#6B6B86">{{ doc.name }}{% if doc.docstatus == 2 %} (CANCELLED){% endif %}</div></div></div>
<table style="width:100%;font-size:13px"><tr><td>Student</td><td><b>{{ doc.student_name }}</b> ({{ doc.student }})</td></tr>
<tr><td>Course</td><td>{{ doc.course_name }}</td></tr><tr><td>Date</td><td>{{ frappe.format(doc.payment_date, {'fieldtype':'Date'}) }}</td></tr>
<tr><td>Mode / Type</td><td>{{ doc.mode }} / {{ doc.payment_type }}</td></tr>{% if doc.reference_no %}<tr><td>Reference</td><td>{{ doc.reference_no }}</td></tr>{% endif %}</table>
<div style="margin-top:16px;padding:14px;background:#ECF1FF;border-radius:9px;display:flex;justify-content:space-between"><b>Amount Paid</b><b style="font-size:20px;color:#2563EB">{{ doc.get_formatted('amount') }}</b></div>
<table style="width:100%;margin-top:14px;font-size:13px"><tr><td>Balance before</td><td style="text-align:right">{{ doc.get_formatted('balance_before') }}</td></tr>
<tr><td>Balance after</td><td style="text-align:right"><b>{{ doc.get_formatted('balance_after') }}</b></td></tr></table></div>"""

CERT = """<div style="font-family:Inter,Arial,sans-serif;max-width:720px;margin:auto;border:3px double #1E1B4B;border-radius:10px;padding:40px;text-align:center">
<div style="font-weight:800;font-size:22px;color:#1E1B4B">{{ frappe.db.get_single_value('Institute Settings','institute_name') }}</div>
<div style="color:#6B6B86;font-size:13px;margin-bottom:22px">Certificate of {{ doc.certificate_type }}</div>
<div style="font-size:13px;color:#6B6B86">This is to certify that</div>
<div style="font-size:28px;font-weight:800;color:#1E1B4B;margin:8px 0">{{ doc.student_name }}</div>
<div style="font-size:13px;color:#6B6B86">has successfully completed</div><div style="font-size:18px;font-weight:700;margin:6px 0">{{ doc.course_name }}</div>
<div style="margin-top:30px;font-size:11px;color:#6B6B86">Certificate No: {{ doc.name }} &middot; Issued {{ frappe.format(doc.issue_date, {'fieldtype':'Date'}) }}<br>
Verify at: {{ doc.verification_url }}</div></div>"""

for name, dtn, html in (("Institute Fee Receipt", "Institute Fee Payment", RECEIPT), ("Institute Certificate", "Institute Certificate", CERT)):
    d = os.path.join(B, "print_format", snake(name)); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "__init__.py"), "a").close()
    json.dump({"doctype": "Print Format", "name": name, "doc_type": dtn, "module": "Institute ERP", "standard": "Yes", "custom_format": 1,
               "print_format_type": "Jinja", "html": html, "default_print_language": "en", "disabled": 0},
              open(os.path.join(d, snake(name) + ".json"), "w"), indent=1)
open(os.path.join(B, "print_format", "__init__.py"), "a").close()

# workspace
shortcuts = [("Open Institute Workspace", "URL", "/institute-erp"), ("Students", "DocType", "Institute Student"), ("Enquiries", "DocType", "Institute Enquiry"),
             ("Admissions", "DocType", "Institute Admission"), ("Fee Payments", "DocType", "Institute Fee Payment"), ("Batches", "DocType", "Institute Batch"),
             ("Attendance", "DocType", "Institute Attendance"), ("Exams", "DocType", "Institute Exam"), ("Courses", "DocType", "Institute Course"),
             ("Certificates", "DocType", "Institute Certificate"), ("Placements", "DocType", "Institute Placement"), ("Settings", "DocType", "Institute Settings")]
content = [{"id": "h1", "type": "header", "data": {"text": "<span class=\"h4\"><b>Institute ERP</b></span>", "col": 12}}]
for i, (l, *_r) in enumerate(shortcuts):
    content.append({"id": f"s{i}", "type": "shortcut", "data": {"shortcut_name": l, "col": 3}})
content.append({"id": "h2", "type": "header", "data": {"text": "<span class=\"h4\"><b>Reports</b></span>", "col": 12}})
links = [{"type": "Link", "label": n, "link_type": "Report", "link_to": n, "is_query_report": 1, "onboard": 0, "hidden": 0, "dependencies": ""} for n in REPORTS]
wd = os.path.join(B, "workspace", "institute_erp"); os.makedirs(wd, exist_ok=True)
json.dump({"doctype": "Workspace", "name": "Institute ERP", "label": "Institute ERP", "title": "Institute ERP", "module": "Institute ERP", "public": 1,
           "icon": "education", "is_hidden": 0, "sequence_id": 1, "content": json.dumps(content),
           "shortcuts": [{"label": l, "type": t, "link_to": (None if t == "URL" else lt), "url": (lt if t == "URL" else None), **({"doc_view": "List"} if t == "DocType" else {})} for l, t, lt in shortcuts],
           "links": [{"type": "Card Break", "label": "Reports", "hidden": 0, "link_count": len(links)}] + links,
           "roles": [{"role": r} for r in ["Institute Admin", "Institute Director", "Institute Principal", "Admission Counsellor", "Institute Accountant", "Institute Trainer", "Institute HR Manager", "Placement Officer"]]},
          open(os.path.join(wd, "institute_erp.json"), "w"), indent=1)
open(os.path.join(B, "workspace", "__init__.py"), "a").close(); open(os.path.join(wd, "__init__.py"), "a").close()
print("assets ok")
