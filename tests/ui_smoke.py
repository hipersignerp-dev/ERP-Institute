#!/usr/bin/env python3
"""Headless smoke test of the built workspace page against a stubbed API (no Frappe needed).
Opens every module for several roles and fails on any JS error. Not a substitute for site tests."""
import json, re, sys, os, asyncio
from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "institute_erp")
html = open(os.path.join(ROOT, "www", "institute-erp.html"), encoding="utf-8").read()
html = html.replace('{{ csrf_token }}', 'tok').replace("{% raw %}", "").replace("{% endraw %}", "")
html = re.sub(r'<script src="https://cdnjs[^>]*></script>', '<script>window.Chart=function(){this.destroy=function(){}};Chart.defaults={font:{}};</script>', html)
html = re.sub(r'<link[^>]*googleapis[^>]*>|<link[^>]*gstatic[^>]*>', '', html)

def fixture(role):
    st = lambda i, n, **k: dict({**dict(status="Active"), **k}, id=i, name=n, gender="Male", dob="2002-01-01", mobile="9" + str(i) * 9, email="a@b.c", place="X", qualification="B.Com", course="C1", courseName="Logistics",
                                 batch="B1", batchName="LSCM-1", branch="BR1", admitDate="2026-11-01", attendance=82, guardian="G", guardianMobile="9", address="A",
                                 totalFee=50000, paid=20000, discount=0, academicYear="2026-27", marks=[dict(exam="Mid", max=100, obtained=70, grade="B+", result="Pass")])
    return dict(me=dict(user="u@x", full_name="Test User", role=role, roles=[], student="STU1", csrf_token="tok"),
        settings=dict(name="Test Institute", email="i@x", phone="1", currency="INR", attendanceThreshold=75, overdueDays=60, academicYear="2026-27", company="Co"),
        academicYears=["2026-27"], branches=[dict(id="BR1", name="Main", code="BR1", city="C", manager="M", company="Co", enabled=1)],
        courses=[dict(id="C1", name="Logistics", code="LSCM", category="Logistics", duration="6 Months", fee=40000, hours=200, certType="Certificate", admissionFee=3000, regFee=1500, examFee=2000, mode="Classroom", status="Active", modules=2, moduleList=[dict(title="M1", hours=10)])],
        batches=[dict(id="B1", name="LSCM-1", code="B1", course="C1", courseName="Logistics", branch="BR1", start="2026-11-01", end="2027-03-01", capacity=30, enrolled=3, trainer="T", trainerId="E1", classroom="R1", mode="Classroom", schedule="Mon-Fri 09:00-11:00", days="Mon-Fri", startTime="09:00", endTime="11:00", status="Running")],
        students=[st("STU1", "Asha K"), st("STU2", "Ravi M", status="Completed")],
        feeTxns=[dict(id="RCP1", student="STU1", studentName="Asha K", amount=20000, mode="Cash", date="2026-11-02", type="Installment", branch="BR1")],
        enquiries=[dict(id="ENQ1", name="Lead", mobile="9", email="", course="C1", courseName="Logistics", branch="BR1", qualification="", place="", source="Website", counsellor="Cn", enqDate="2026-12-01", followup="2026-12-18", priority="High", stage="New Enquiry", notes="", admission=None, activities=[dict(t="Created", d="2026-12-01", by="Cn")])],
        employees=[dict(id="E1", name="Trainer One", gender="Male", designation="Trainer", dept="Academics", mobile="9", email="", branch="BR1", joining="2025-01-01", status="Active", salary=30000, isTrainer=True)],
        employers=[dict(id="EM1", name="Acme", industry="Log", contact="C", phone="1", status="Active")],
        inventory=[dict(id="I1", name="Laptop", type="ASSET", stock=3, reorder=5, category="Comp", value=50000, branch="BR1")],
        placements=[dict(id="P1", student="STU2", studentName="Ravi M", employer="EM1", job="Exec", stage="Placed", package=300000, internship=False, branch="BR1")],
        certificates=[dict(id="HSI-1", student="STU2", studentName="Ravi M", courseName="Logistics", type="Course Completion", issued="2026-12-05", status="Valid", branch="BR1")],
        materials=[dict(id="M1", title="Notes", course="C1", type="PDF", file="/private/files/x.pdf", url=None, liveOn=None)],
        assignments=[dict(id="A1", title="Case", batch="B1", due="2026-12-20", submissions=1, grading=1)],
        comms=[dict(id="L1", channel="Email", student="STU1", mobile="a@b.c", message="Hello", status="Provider Not Configured", direction="Outbound", when="2026-12-10 10:00:00")],
        integrations=[dict(name="WhatsApp Business", category="Messaging", description="d", enabled=0, status="Not Configured")],
        notifications=[dict(id=1, name="N1", type="Alert", title="T", desc="D", time="1h ago", read=False, icon="bell", color="amber")],
        stats=dict(markedToday=5, absentToday=1, examsScheduled=1, pendingMarks=1, publishedExams=1, passRate=90, months=["Jul","Aug","Sep","Oct","Nov","Dec"], monthlyAdmissions=[1,2,3,4,5,6], monthlyCollection=[1e5]*6, monthlyExpenses=[5e4]*6, expenseBreakdown=[dict(name="Rent", amount=1e5)], courseProgress=dict(C1=40)),
        trainers=[dict(id="E1", name="Trainer One")])

ROUTES = ["dashboard","crm","admissions","students","courses","batches","attendance","lms","examinations","fees","accounts","hr","inventory","placements","communication","certificates","reports","integrations","settings"]

async def run():
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for role in ["Institute Admin", "Admission Counsellor", "Accountant", "Trainer", "Principal", "HR Manager", "Placement Officer", "Student", "Parent"]:
            pg = await b.new_page()
            pg.on("pageerror", lambda e, r=role: errs.append((r, "pageerror", str(e))))
            pg.on("console", lambda m, r=role: errs.append((r, "console", m.text)) if m.type == "error" and "ERR_" not in m.text and "Failed to load resource" not in m.text else None)
            fx = fixture(role)
            async def handler(route):
                u = route.request.url
                m = re.search(r"institute_erp\.api\.(\w+)", u)
                name = m.group(1) if m else ""
                body = {"me": fx["me"], "bootstrap": fx}.get(name, {"ok": 1})
                if name == "student_detail": body = dict(attendance=[dict(date="2026-12-01", status="Present")], documents=[dict(document_type="ID Proof", file="/x", verified=1)], comms=[], placements=[])
                if name == "receipt": body = dict(id="RCP1", date="2026-11-02", amount=20000, mode="Cash", type="Installment", student="STU1", studentName="Asha K", courseName="Logistics", branch="Main", totalFee=50000, paid=20000, balance=30000, cancelled=False)
                if name == "verify_certificate": body = dict(valid=True, status="Valid", student_name="Ravi", course="L", type="CC", issued="2026-12-05")
                await route.fulfill(status=200, content_type="application/json", body=json.dumps({"message": body}))
            await pg.route("**/api/method/**", handler)
            await pg.route("http://test.local/institute-erp", lambda route: route.fulfill(status=200, content_type="text/html", body=html))
            await pg.goto("http://test.local/institute-erp")
            try:
                await pg.wait_for_selector("#app:not(.hidden)", timeout=8000)
            except Exception:
                print("LOGIN DIV:", (await pg.inner_text("#login"))[:300]); errs.append((role, "boot", "app did not show")); await pg.close(); continue
            routes = ["myportal", "lms"] if role in ("Student", "Parent") else ROUTES
            for r in routes:
                try: await pg.evaluate(f"go('{r}')")
                except Exception as e: errs.append((role, r, str(e)[:300]))
                await pg.wait_for_timeout(120)
            if role == "Institute Admin":
                for call in ["go('studentDetail',{id:'STU1'})", "enquiryDetail('ENQ1')", "courseDetail('C1')", "formEnquiry()", "formAdmission()", "formStudent()", "formCourse()", "formBatch()", "formEmployee()", "formPayment()", "formInventory()", "formEmployer()", "formPlacement()", "formExam()", "formMaterial()", "formBranch()", "formTransfer('STU1')", "formMessage('STU1')", "sendReminders()", "showReceipt('RCP1')", "formIntegration('WhatsApp Business')", "openNotifs({stopPropagation(){},currentTarget:document.body})"]:
                    
                    try: await pg.evaluate(call)
                    except Exception as e: errs.append((role, call, str(e)[:300]))
                    await pg.wait_for_timeout(120)
                for tab in range(9):
                    try: await pg.evaluate(f"stuTab={tab};go('studentDetail',{{id:'STU1'}})")
                    except Exception as e: errs.append((role, "tab%d" % tab, str(e)[:300]))
                    await pg.wait_for_timeout(150)
                await pg.evaluate("batchView='timetable';go('batches')"); await pg.wait_for_timeout(100)
                await pg.evaluate("crmView='list';go('crm')"); await pg.wait_for_timeout(100)
                await pg.evaluate("document.getElementById('attBatch')&&0")
                # navigation: forward, in-app Back button, browser Back, deep link
                await pg.goto("http://test.local/institute-erp"); await pg.wait_for_selector("#app:not(.hidden)", timeout=8000)
                await pg.evaluate("go('students')"); await pg.wait_for_timeout(150)
                await pg.evaluate("go('studentDetail',{id:'STU1'})"); await pg.wait_for_timeout(150)
                if not await pg.query_selector(".nav-back"): errs.append((role, "nav", "no Back button on inner page"))
                await pg.click(".nav-back"); await pg.wait_for_timeout(250)
                st = await pg.evaluate("STATE.route")
                if st != "students": errs.append((role, "nav", "Back from student profile went to " + st))
                await pg.go_back(); await pg.wait_for_timeout(250)
                st = await pg.evaluate("STATE.route")
                if st != "dashboard": errs.append((role, "nav", "browser Back went to " + st))
                await pg.go_forward(); await pg.wait_for_timeout(250)
                st = await pg.evaluate("STATE.route")
                if st != "students": errs.append((role, "nav", "browser Forward went to " + st))
                await pg.goto("http://test.local/institute-erp#/fees"); await pg.wait_for_selector("#app:not(.hidden)", timeout=8000); await pg.wait_for_timeout(200)
                st = await pg.evaluate("STATE.route")
                if st != "fees": errs.append((role, "nav", "deep link #/fees opened " + st))
            await pg.close()
        await b.close()
    for e in errs: print("ERR", e)
    print("smoke test:", "FAIL" if errs else "ok", len(errs), "errors")
    sys.exit(1 if errs else 0)
asyncio.run(run())
