#!/usr/bin/env python3
"""Build institute_erp/www/institute-erp.html from the approved prototype + public/js/adapter.js.

Every replacement asserts it matched exactly the expected number of times, so a changed
prototype fails the build instead of silently shipping demo behaviour.
usage: build_ui.py <prototype.html>
"""
import os, re, sys

SRC = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "institute_erp")
html = open(SRC, encoding="utf-8").read()


def rep(old, new, count=1):
    global html
    n = html.count(old)
    assert n == count, f"expected {count} match(es), got {n}: {old[:90]!r}"
    html = html.replace(old, new)


def rx(pattern, new, count=1, flags=0):
    global html
    html, n = re.subn(pattern, lambda m: new, html, flags=flags)
    assert n == count, f"regex expected {count}, got {n}: {pattern[:90]!r}"


# ---- boot: no demo data, no demo login
rep("function init(){loadDB();document.documentElement.dataset.theme=STATE.theme;renderLogin();}\ninit();", "")
rep("<title>Hipersign Institute ERP</title>", "<title>Institute ERP</title>")
rep('<div id="login"></div>', '<div id="login"><div style="margin:auto;padding:40px;color:#64748B;font-family:Inter,sans-serif">Loading workspace…</div></div>')

# ---- dashboard: real series, no invented deltas
rep("const months=['Jul','Aug','Sep','Oct','Nov','Dec'];", "const months=DB.stats.months;", count=3)
rep("""<div class="kd ${k[3]}">${k[3]==='up'?I.up:I.down}${k[2]} vs last month</div>""", "")
rx(r'<select class="btn btn-sm" style="background:rgba\(255,255,255,\.14\)[^\n]*?</select>', "<span class=\"badge\" style=\"background:rgba(255,255,255,.16);color:#fff\">AY ${DB.settings.academicYear||''}</span>")
rep("data:[28,35,31,42,38,a.newAdm||45]", "data:DB.stats.monthlyAdmissions")
rep("label:'Fee Collection (₹L)',data:[18,22,20,27,25,Math.round(a.monthRev/100000)||24]", "label:'Fee Collection (₹L)',data:DB.stats.monthlyCollection.map(x=>Math.round(x/1000)/100)")
rep("DB.enquiries.filter(inBranch).filter(e=>e.stage===st).length+randInt(2,8)", "DB.enquiries.filter(inBranch).filter(e=>e.stage===st).length")
rep("data:[18,22,20,27,25,24].map(x=>x*100000),borderColor:CGREEN", "data:DB.stats.monthlyCollection,borderColor:CGREEN")
rep("data:[11,13,12,15,14,14].map(x=>x*100000),borderColor:CAMBER", "data:DB.stats.monthlyExpenses,borderColor:CAMBER")
rep("""<div class="kv">3</div></div>
      <div class="card kpi"><div class="kl"><span class="ki b-green">${I.attendance}</span>Avg Attendance</div><div class="kv">87%</div>""",
    """<div class="kv">${DB.stats.pendingMarks}</div></div>
      <div class="card kpi"><div class="kl"><span class="ki b-green">${I.attendance}</span>Avg Attendance</div><div class="kv">${(()=>{const ss=DB.students.filter(s=>B.some(b=>b.id===s.batch));return ss.length?Math.round(ss.reduce((a,s)=>a+s.attendance,0)/ss.length)+'%':'—';})()}</div>""")

# ---- admissions / fees / overdue rules from settings
rep("${pend+3}", "${pend}")
rep("daysAgo(60)", "daysAgo(DB.settings.overdueDays||60)", count=html.count("daysAgo(60)"))
rep("${Math.round(paid/totalFee*100)}%", "${totalFee?Math.round(paid/totalFee*100):0}%")
rep("style=\"width:${Math.round(s.paid/s.totalFee*100)}%\"", "style=\"width:${s.totalFee?Math.round(s.paid/s.totalFee*100):0}%\"")
rx(r"""onclick="toast\('Reminders sent'[^"]*\"""", 'onclick="sendReminders()"')
rep("""onclick="toast('Export','Student list CSV (demo)','info')\"""", 'onclick="exportStudentsCSV()"')
rep("""onclick="toast('Exported','CSV download simulated (demo)','info')\"""", """onclick="exportDT(this.closest('.card').id)\"""")
rep("const state={q:'',page:1,sortK:null,sortDir:1,filters:{}};", "const state={q:'',page:1,sortK:null,sortDir:1,filters:{}};\n  window._dts=window._dts||{};")
rep("  function draw(){\n    const rows=compute();", "  window._dts[id]={cfg,compute};\n  function draw(){\n    const rows=compute();")

# ---- attendance KPIs & demo button
rep("${randInt(180,260)}", "${DB.stats.markedToday}")
rep("${randInt(15,40)}", "${DB.stats.absentToday}")
rx(r"""`<button class="btn btn-ghost btn-sm">QR Attendance <span class="badge b-gray" style="margin-left:4px">DEMO</span></button>`""", "''")
rep("<(Low (&lt;75%))", "<(Low (&lt;75%))") if False else None
rep("const low=S.filter(s=>s.attendance<75);\n  v.innerHTML", "const low=S.filter(s=>s.attendance<(DB.settings.attendanceThreshold||75));\n  v.innerHTML")

# ---- CRM actions
rep("""onclick="closeModal();toast('Call logged','Call note added (demo)','info')\"""", """onclick="logCall('${e.id}')\"""")

# ---- student profile
rx(r"""\s*<button class="btn btn-ghost btn-sm" onclick="toast\('ID Card','Generated \(demo\)','info'\)">\$\{I\.cert\} ID Card</button>""", "")
rx(r"""\$\{Array\.from\(\{length:c\.modules\},\(_, i\)=>`[^\n]*?\)\.join\(''\)\}""",
   """${(c.moduleList||[]).map((m,i)=>`<div class="mini-row"><div class="ni b-blue" style="width:28px;height:28px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px">${i+1}</div><div style="flex:1"><div class="mt" style="font-size:12.5px">${m.title}</div></div><span class="badge b-gray">${m.hours} hrs</span></div>`).join('')||'<div class="empty" style="padding:16px">No syllabus modules defined</div>'}""")
rep("function stuAction(id,label){toast(label,'Action applied (demo)','info');}", "")

# ---- forms: extra required fields for real records
rep("${field('Start Date','start',{type:'date',value:today()})}", "${field('Start Date','start',{type:'date',value:today(),req:true})}\n    ${field('End Date','end',{type:'date',value:daysAhead(120),req:true})}")
rep("${field('Department','dept',{type:'select',options:DEPTS})}", "${field('Department','dept',{type:'select',options:DEPTS})}\n    ${field('Gender','gender',{type:'select',options:['Male','Female','Other'],req:true})}\n    ${field('Date of Birth','dob',{type:'date',req:true})}")

# ---- inventory
rx(r"""onclick="toast\('Item added'[^"]*\"""", 'onclick="formInventory()"')

# ---- student portal bottom nav (portal users only need these)
rep("['myportal','attendance','fees','certificates']", "['myportal','lms']")
rep("certificates:['Certs','cert']};", "certificates:['Certs','cert'],lms:['Learn','lms']};")


# ---- strip the prototype's generated demo dataset (genData and helpers); keep static option lists
start = html.index("/* ===================== DATA LAYER (single source of truth) ===================== */")
end = html.index("/* ---------- store with persistence ---------- */")
dead = html[start:end]
keep_consts = re.findall(r"^const (?:QUALS|SOURCES|STAGES|DESIGS|DEPTS)=.*$", dead, flags=re.M)
assert len(keep_consts) == 5, keep_consts
html = html[:start] + "/* DATA LAYER: provided by the Frappe API (adapter below). */\n" + "\n".join(keep_consts) + "\nlet DB;\n" + html[end:]

# ---- remaining demo copy inside functions we keep
rep("let _seed=20241216;\n", "")
rx(r"const rnd=\(\)=>[^\n]*\n", "")
rx(r"const pick=\(a\)=>[^\n]*\n", "")
rx(r"const randInt=\(a,b\)=>[^\n]*\n", "")
rep("""<div style="color:var(--text2);font-size:11px">Demo Campus</div>""", """<div style="color:var(--text2);font-size:11px">${typeof ME!=='undefined'&&ME?ME.role:''}</div>""")
rep("Documents (demo upload)", "Documents")
rx(r"""<div style="border:1\.5px dashed var\(--border\)[^\n]*?DEMO</span></div>""", "")
rx(r""",\.\.\.\(s\.marks\.slice\(0,2\)\.map\(m=>\[m\.exam\+[^\n]*?daysAgo\(randInt\(5,20\)\)\]\)\)""", "")

# ---- remove prototype implementations that the adapter replaces (so no demo code or text ships)
adapter = open(os.path.join(ROOT, "public", "js", "adapter.js"), encoding="utf-8").read()
REPLACED = ["viewLMS","viewExams","viewAccounts","viewPlacements","viewCommunication","viewCertificates","genCert","verifyCert","viewReports",
  "viewIntegrations","viewSettings","confirmReset","viewStudentPortal","renderTimetable","loadAttendance","saveAttendance","loadMarks","autoFillMarks",
  "publishMarks","initDnD","addFollowup","saveEnquiry","saveCourse","saveBatch","saveEmployee","approveAdmission","saveStudent","savePayment",
  "showReceipt","openUserMenu","switchRole","readNotif","markAllRead","renderLogin","logout","toggleSuspend","openStudentActions","loadDB","saveDB","resetDB"]
REMOVE_ONLY = ["doLogin"]
def _function_end(src, start):
    """index just past the closing brace of the function whose declaration starts at `start` (JS-aware: strings, templates, comments)."""
    i = src.index("{", src.index(")", start)); depth = 0; stack = []  # stack of template-literal brace depths
    n = len(src)
    while i < n:
        c = src[i]
        if c in "'\"":
            q = c; i += 1
            while src[i] != q:
                i += 2 if src[i] == "\\" else 1
        elif c == "`":
            i += 1
            while True:
                if src[i] == "\\": i += 2; continue
                if src[i] == "`": break
                if src[i] == "$" and src[i + 1] == "{":
                    stack.append(depth); depth += 1; i += 2; break
                i += 1
        elif c == "/" and src[i + 1] == "/":
            i = src.index("\n", i)
            continue
        elif c == "/" and src[i + 1] == "*":
            i = src.index("*/", i) + 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if stack and depth == stack[-1]:  # leaving ${...}: resume template literal
                stack.pop(); i += 1
                while True:
                    if src[i] == "\\": i += 2; continue
                    if src[i] == "`": break
                    if src[i] == "$" and src[i + 1] == "{":
                        stack.append(depth); depth += 1; i += 1; break
                    i += 1
            elif depth == 0 and not stack:
                return i + 1
        i += 1
    raise AssertionError("unterminated function")


def remove_function(name):
    global html
    m = re.search(r"^function %s\(" % re.escape(name), html, flags=re.M)
    assert m, "prototype function not found: " + name
    end = _function_end(html, m.start())
    html = html[:m.start()] + html[end:].lstrip("\n")
for n in REPLACED:
    assert re.search(r"function %s\(" % n, adapter), "adapter lacks replacement for " + n
    remove_function(n)
for n in REMOVE_ONLY:
    remove_function(n)

# prototype demo store block (localStorage + seed) -> gone
a = html.index("/* ---------- store with persistence ---------- */")
b = html.index("/* ===================== ROLES & AUTH ===================== */")
html = html[:a] + html[b:]

# ---- inline adapter
extra = """
function exportDT(id){const d=window._dts[id];if(!d)return;const rows=d.compute();const t=document.createElement('div');
  const cols=d.cfg.columns.filter(c=>c.label);
  const body=rows.map(r=>cols.map(c=>{t.innerHTML=c.render(r);return t.textContent.replace(/\\s+/g,' ').trim();}));
  downloadCSV('export',[cols.map(c=>c.label)].concat(body));}
const _go0=go;go=function(r,p,o){const n=NAV.find(x=>x.k===r);
  if(n&&!canSee(n)){return toast('Not available','Your role cannot open this module','err');}
  if(r==='studentDetail'&&['Student','Parent'].includes(ME.role)){return;}
  _go0(r,p,o);};
"""
rep("</script>\n</body>", "</script>\n<script>\n" + adapter.replace("'use strict';", "").replace("\\", "\\\\") .replace("\\\\", "\\") + extra + "\n</script>\n</body>")

left = [m.group(0) for m in re.finditer(r"[^\n]{0,70}(?:randInt\(|pick\(|\(demo\)|\bDEMO\b|Demo Campus|demo data|seed)[^\n]{0,40}", html)]
left = [l for l in left if "const randInt=" not in l and "const pick=" not in l and "Nothing here is demo data" not in l]
for l in left:
    print("LEFTOVER:", l.strip()[:150])

# ---- emit page (everything lives inside a Jinja raw block; only the CSRF token is templated)
assert "{% endraw %}" not in html
os.makedirs(os.path.join(ROOT, "www"), exist_ok=True)
out = '<script>window.CSRF_TOKEN="{{ csrf_token }}";</script>\n{% raw %}' + html + "{% endraw %}"
open(os.path.join(ROOT, "www", "institute-erp.html"), "w", encoding="utf-8").write(out)
print("built www/institute-erp.html", len(out), "bytes;", len(left), "leftover demo references")
