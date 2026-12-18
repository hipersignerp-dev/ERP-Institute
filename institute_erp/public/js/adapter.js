/* Institute ERP — data adapter.
 * Loaded AFTER the (unchanged-looking) prototype script by scripts/build_ui.py.
 * It replaces the localStorage/random-number data layer with the Frappe API.
 * Rules: the server decides; the browser only displays. Nothing here is demo data. */
'use strict';
const API_BASE = '/api/method/institute_erp.api.';
let ME = null;

/* ---------------- transport ---------------- */
function _csrf() { return window.CSRF_TOKEN || (ME && ME.csrf_token) || ''; }
function _errText(j) {
  try {
    if (j._server_messages) { const m = JSON.parse(j._server_messages).map(x => JSON.parse(x).message); return m.join(' ').replace(/<[^>]+>/g, ''); }
    if (j.exception) return String(j.exception).split(':').slice(1).join(':').trim() || String(j.exception);
  } catch (e) { }
  return 'Request failed';
}
/* The CSRF token is taken from the live session (a GET call is never CSRF checked), so a cached page can never carry a stale one. */
async function _freshSession() {
  const r = await fetch(API_BASE + 'me', { method: 'GET', credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
  let j = {}; try { j = await r.json(); } catch (e) { }
  if (r.status === 401 || r.status === 403 || (j.exc_type && /Authentication|Permission|Session/i.test(j.exc_type))) { location.href = '/login?redirect-to=/institute-erp'; throw new Error('Session expired'); }
  if (!r.ok || !j.message) throw new Error(_errText(j));
  if (j.message.csrf_token) window.CSRF_TOKEN = j.message.csrf_token;
  return j.message;
}
async function api(method, args, opts, _retried) {
  opts = opts || {};
  if (!window.CSRF_TOKEN && method !== 'me') { try { await _freshSession(); } catch (e) { } }
  const r = await fetch(API_BASE + method, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-Frappe-CSRF-Token': _csrf(), 'Accept': 'application/json' },
    body: JSON.stringify(args || {})
  });
  let j = {}; try { j = await r.json(); } catch (e) { }
  if (!_retried && (j.exc_type === 'CSRFTokenError' || /Invalid Request/i.test(JSON.stringify(j)) && r.status === 400)) { await _freshSession(); return api(method, args, opts, true); }
  if (r.status === 401 || r.status === 403 && /login|session/i.test(JSON.stringify(j))) { location.href = '/login?redirect-to=/institute-erp'; throw new Error('Session expired'); }
  if (!r.ok) { const t = _errText(j); if (!opts.quiet) toast('Could not complete', t, 'err'); throw new Error(t); }
  return j.message;
}
async function uploadFile(file) {
  const fd = new FormData(); fd.append('file', file, file.name); fd.append('is_private', '1');
  const r = await fetch('/api/method/upload_file', { method: 'POST', credentials: 'same-origin', headers: { 'X-Frappe-CSRF-Token': _csrf() }, body: fd });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.message) { const t = _errText(j); toast('Upload failed', t, 'err'); throw new Error(t); }
  return j.message.file_url;
}
/* run an action: busy-guard, then refresh data and re-render */
let _busy = false;
async function act(fn, okTitle, okDesc) {
  if (_busy) return; _busy = true;
  try { const res = await fn(); await refresh(); if (okTitle) toast(okTitle, okDesc || ''); return res; }
  catch (e) { /* already toasted */ } finally { _busy = false; }
}
async function refresh(rerender = true) {
  const keep = { route: STATE.route, params: STATE.params, branch: STATE.branch };
  const d = await api('bootstrap', {}, { quiet: true });
  ME = d.me; DB = d;
  DB.students.forEach(s => { s.mobile = s.mobile || ''; s.marks = s.marks || []; });
  DB.employees.forEach(e => { e.mobile = e.mobile || ''; });
  DB.enquiries.forEach(e => { e.mobile = e.mobile || ''; });
  STATE.role = ME.role;
  if (rerender && !$('#app').classList.contains('hidden')) { closeModalSoft(); renderShell(); renderRoute(); }
}
function closeModalSoft() { /* keep drawers/modals open only when a handler closes them */ }

/* ---------------- boot / auth ---------------- */
function loadDB() { }
function saveDB() { }
function resetDB() { }
function renderLogin() { }
function confirmReset() { }
function logout() { fetch('/api/method/logout', { method: 'POST', credentials: 'same-origin', headers: { 'X-Frappe-CSRF-Token': _csrf() } }).finally(() => { location.href = '/login'; }); }
function switchRole() { toast('Roles are set by your administrator', 'Ask an Institute Admin to change your roles in Frappe.', 'info'); }
function openUserMenu(ev) {
  popMenu(ev, `
  <div style="padding:11px;display:flex;align-items:center;gap:11px;border-bottom:1px solid var(--border);margin-bottom:5px">
    <div class="avatar" style="width:38px;height:38px">${initials(ME.full_name || 'U')}</div>
    <div><div style="font-weight:700;font-size:13px">${ME.full_name}</div><div style="color:var(--text2);font-size:11.5px">${ME.user} · ${ME.role}</div></div>
  </div>
  <button class="menu-item" onclick="location.href='/app'">${I.settings} Open Frappe Desk</button>
  <button class="menu-item" onclick="go('settings')">${I.settings} Settings</button>
  <button class="menu-item" onclick="logout()" style="color:var(--error)">${I.logout} Log out</button>`, 250);
}
/* sidebar / topbar user chip: real name, real institute */
const _renderSidebar0 = renderSidebar;
renderSidebar = function () {
  _renderSidebar0();
  const n = $('#sidebar .sb-user .sb-foot-txt');
  if (n && ME) n.innerHTML = `<div style="font-weight:600;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${ME.full_name}</div><div style="color:var(--text2);font-size:11px">${ME.role}</div>`;
  const av = $('#sidebar .sb-user .avatar'); if (av && ME) av.textContent = initials(ME.full_name || 'U');
  const bn = $('#sidebar .sb-brand'); if (bn && DB.settings) bn.innerHTML = `${DB.settings.name || 'Institute'}<small>Institute ERP</small>`;
};

async function boot() {
  try {
    document.documentElement.dataset.theme = STATE.theme;
    ME = await _freshSession();
    await refresh(false);
    $('#login').classList.add('hidden'); $('#app').classList.remove('hidden');
    STATE.route = ['Student', 'Parent'].includes(ME.role) ? 'myportal' : 'dashboard';
    const _deep = _navParse(); if (_deep) { STATE.route = _deep.route; STATE.params = _deep.params; }
    history.replaceState({ inst: 1, route: STATE.route, params: STATE.params || {}, depth: 0 }, '', _navUrl(STATE.route, STATE.params));
    renderShell(); renderRoute();
    if (!DB.branches.length && ['Institute Admin', 'Director'].includes(ME.role))
      setTimeout(() => toast('Set up your institute', 'No branches yet. Open Settings → Branches to add the first one, then courses and batches.', 'info'), 600);
  } catch (e) {
    $('#login').innerHTML = `<div style="margin:auto;max-width:460px;padding:40px;text-align:center"><h2>Unable to load the workspace</h2><p style="color:var(--text2)">${String(e.message || e)}</p><a class="btn btn-primary" href="/login?redirect-to=/institute-erp">Sign in</a></div>`;
  }
}

/* ---------------- notifications ---------------- */
function readNotif(id) { const n = DB.notifications.find(x => x.id === id); if (n) { n.read = true; api('mark_notification_read', { name: n.name }, { quiet: true }); } closeMenus(); renderTopbar(); }
function markAllRead() { DB.notifications.forEach(n => n.read = true); api('mark_notification_read', {}, { quiet: true }); closeMenus(); renderTopbar(); toast('All caught up', 'Notifications marked read', 'info'); }

/* ---------------- CRM ---------------- */
function saveEnquiry() {
  const d = readForm($('#fEnq')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  act(() => api('save_enquiry', { data: { student_name: d.name, mobile: d.mobile, email: d.email, course: d.course, branch: d.branch, qualification: d.qualification, place: d.place, source: d.source, priority: d.priority, notes: d.notes } }), 'Enquiry created', d.name + ' added to pipeline').then(() => closeModal());
}
function initDnD() {
  let dragId = null;
  $$('.kcard').forEach(c => { c.ondragstart = () => { dragId = c.dataset.id; c.classList.add('drag'); }; c.ondragend = () => { c.classList.remove('drag'); $$('.kcol').forEach(k => k.classList.remove('over')); }; c.onclick = () => enquiryDetail(c.dataset.id); });
  $$('.kcards').forEach(col => {
    col.ondragover = e => { e.preventDefault(); col.closest('.kcol').classList.add('over'); };
    col.ondragleave = () => col.closest('.kcol').classList.remove('over');
    col.ondrop = e => {
      e.preventDefault(); const st = col.dataset.stage; const enq = DB.enquiries.find(x => x.id === dragId);
      if (!enq || enq.stage === st) return;
      if (st === 'Admitted') return toast('Use "Convert to Admission"', 'An enquiry becomes Admitted only when its admission is approved.', 'info');
      act(() => api('set_enquiry_stage', { name: enq.id, stage: st }), 'Stage updated', enq.name + ' → ' + st);
    };
  });
}
function addFollowup(id) { act(() => api('add_followup', { name: id }), 'Follow-up scheduled', 'In 2 days').then(() => enquiryDetail(id)); }
function logCall(id) { act(() => api('log_call', { name: id, note: 'Call logged' }), 'Call logged', '').then(() => enquiryDetail(id)); }

/* ---------------- admission (real document upload) ---------------- */
const DOC_TYPES = ['Photograph', 'ID Proof', 'Previous Certificate', 'Address Proof', 'Admission Form'];
let _admDocs = [];
const _formAdmission0 = formAdmission;
formAdmission = function (enq) {
  _formAdmission0(enq); _admDocs = [];
  const secs = $$('#fAdm .form-sec'); secs.forEach(s => { if (/Documents/.test(s.textContent)) s.textContent = 'Documents (upload at least one — verified on approval)'; });
  const f = $$('#fAdm .field.fg-full').find(x => /Upload documents/.test(x.textContent));
  if (f) f.innerHTML = `<label>Upload documents</label>
    <input type="file" id="admFile" multiple accept="image/*,.pdf" style="margin-bottom:8px">
    <div id="admDocs" style="font-size:12.5px;color:var(--text2)">No documents attached yet.</div>`;
  const inp = $('#admFile'); if (inp) inp.onchange = async () => {
    for (const file of inp.files) {
      if (file.size > 5 * 1024 * 1024) { toast('File too large', file.name + ' is over 5 MB', 'err'); continue; }
      try { const url = await uploadFile(file); _admDocs.push({ file: url, name: file.name, document_type: _admDocs.length ? 'Previous Certificate' : 'ID Proof' }); } catch (e) { }
    }
    inp.value = ''; drawAdmDocs();
  };
};
function drawAdmDocs() {
  const b = $('#admDocs'); if (!b) return;
  b.innerHTML = _admDocs.length ? _admDocs.map((d, i) => `<div style="display:flex;gap:8px;align-items:center;margin:4px 0">
      <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)">${d.name}</span>
      <select onchange="_admDocs[${i}].document_type=this.value" style="padding:5px 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text)">${DOC_TYPES.map(t => `<option ${t === d.document_type ? 'selected' : ''}>${t}</option>`).join('')}</select>
      <button class="ra" title="Remove" onclick="_admDocs.splice(${i},1);drawAdmDocs()">${I.x}</button></div>`).join('') : 'No documents attached yet.';
}
function approveAdmission(enqId) {
  const d = readForm($('#fAdm')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  if (!_admDocs.length) return toast('Documents required', 'Attach at least one document (e.g. ID proof) before approving.', 'err');
  act(async () => {
    const r = await api('approve_admission', { data: { applicant_name: d.name, dob: d.dob || null, gender: d.gender, mobile: d.mobile, email: d.email, place: d.place, address: d.address, guardian_name: d.guardian, guardian_mobile: d.guardianMobile, qualification: d.qualification, course: d.course, branch: d.branch, batch: d.batch, admission_date: d.admitDate, enquiry: enqId || null }, documents: _admDocs.map(x => ({ document_type: x.document_type, file: x.file })) });
    closeModal(); return r;
  }, 'Admission approved', 'Student profile and fee schedule created').then(r => { if (r && r.student) setTimeout(() => go('studentDetail', { id: r.student }), 300); });
}

/* ---------------- masters ---------------- */
function saveCourse() {
  const d = readForm($('#fCourse')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  act(async () => { await api('save_course', { data: { course_name: d.name, course_code: d.code, category: d.category, duration: d.duration, course_fee: +d.fee, total_hours: +d.hours || 0, certificate_type: d.certType, mode: d.mode } }); closeModal(); }, 'Course created', d.name);
}
function saveBatch() {
  const d = readForm($('#fBatch')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  const tr = DB.employees.find(e => e.name === d.trainer);
  act(async () => { await api('save_batch', { data: { batch_name: d.name, course: d.course, branch: d.branch, trainer: tr ? tr.id : null, start_date: d.start, end_date: d.end, capacity: +d.capacity, classroom: d.classroom, schedule: d.schedule } }); closeModal(); }, 'Batch created', d.name);
}
function saveEmployee() {
  const d = readForm($('#fEmp')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  act(async () => { await api('save_employee', { data: { name: d.name, designation: d.designation, dept: d.dept, mobile: d.mobile, email: d.email, branch: d.branch, joining: d.joining, salary: d.salary, gender: d.gender, dob: d.dob } }); closeModal(); }, 'Employee added', d.name);
}
function saveStudent() {
  const d = readForm($('#fStu')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  act(async () => { const id = await api('save_student', { data: { student_name: d.name, mobile: d.mobile, email: d.email, gender: d.gender, course: d.course, batch: d.batch, branch: d.branch, admission_date: d.admitDate } }); closeModal(); return id; }, 'Student created', d.name).then(id => { if (id) go('studentDetail', { id }); });
}

/* ---------------- fees ---------------- */
function savePayment() {
  const id = $('#payStudent').value, amt = +$('[name=amount]').value;
  if (!id) return toast('Select a student', '', 'err'); if (!amt || amt <= 0) return toast('Enter a valid amount', '', 'err');
  const mode = $('[name=mode]').value, date = $('[name=date]').value, type = $('[name=type]').value;
  act(async () => { const r = await api('record_payment', { student: id, amount: amt, mode, date, payment_type: type }); closeModal(); return r; }, 'Payment recorded', fmtINR(amt)).then(r => { if (r) setTimeout(() => showReceipt(r.receipt), 300); });
}
async function showReceipt(rcpId) {
  let r; try { r = await api('receipt', { name: rcpId }); } catch (e) { return; }
  const br = r.branch || '';
  openModal(`<div class="modal-head"><h3>Payment Receipt</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div>
  <div class="modal-body"><div id="receipt" style="border:1px solid var(--border);border-radius:11px;padding:22px">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid var(--navy);padding-bottom:14px;margin-bottom:14px">
      <div><div style="font-weight:800;font-size:17px;font-family:Sora">${DB.settings.name}</div><div style="color:var(--text2);font-size:12px">${br}</div></div>
      <div style="text-align:right"><div style="font-weight:700">RECEIPT${r.cancelled ? ' (CANCELLED)' : ''}</div><div style="font-size:12px;color:var(--text2)">${r.id}</div></div></div>
    <div class="form-grid" style="gap:11px">${[['Student', r.studentName], ['Student ID', r.student], ['Course', r.courseName], ['Date', fmtDate(r.date)], ['Payment Mode', r.mode], ['Type', r.type]].map(([k, v]) => `<div><div style="color:var(--text2);font-size:11.5px">${k}</div><div style="font-weight:600">${v || '—'}</div></div>`).join('')}</div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-top:16px;padding:14px;background:var(--blue-soft);border-radius:9px"><span style="font-weight:600">Amount Paid</span><span style="font-weight:800;font-size:22px;color:var(--blue)">${fmtINR(r.amount)}</span></div>
    <div class="stat-row" style="margin-top:14px"><div class="stat"><div class="sl">Total Fee</div><div class="sv" style="font-size:15px">${fmtINR(r.totalFee)}</div></div><div class="stat"><div class="sl">Total Paid</div><div class="sv" style="font-size:15px;color:var(--success)">${fmtINR(r.paid)}</div></div><div class="stat"><div class="sl">Balance</div><div class="sv" style="font-size:15px;color:${r.balance > 0 ? 'var(--warning)' : 'var(--success)'}">${fmtINR(r.balance)}</div></div></div>
  </div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="window.open('/api/method/frappe.utils.print_format.download_pdf?doctype=Institute%20Fee%20Payment&name=${encodeURIComponent(r.id)}&format=Institute%20Fee%20Receipt','_blank')">Download PDF</button><button class="btn btn-ghost" onclick="window.print()">Print</button><button class="btn btn-primary" onclick="closeModal()">Done</button></div>`);
}
function sendReminders() {
  const n = DB.students.filter(inBranch).filter(s => s.totalFee - s.paid > 0 && ['Active', 'On Leave'].includes(s.status)).length;
  openModal(`<div class="modal-head"><h3>Send fee reminders</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div>
  <div class="modal-body"><p style="color:var(--text2)">${n} student(s) have an outstanding balance. Messages are queued and sent <b>only through a configured provider</b>. Email uses your site's outgoing email account; SMS needs SMS Settings; WhatsApp stays "Provider Not Configured" until an approved provider is set up.</p>
  <div class="field" style="margin-top:12px"><label>Channel</label><select id="remCh"><option>Email</option><option>SMS</option><option>WhatsApp</option><option>In-app</option></select></div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="doReminders()">Queue reminders</button></div>`);
}
function doReminders() { const ch = $('#remCh').value; act(async () => { const r = await api('send_fee_reminders', { channel: ch, branch: STATE.branch === 'ALL' ? null : STATE.branch }); closeModal(); return r; }).then(r => { if (r) toast('Reminders queued', r.queued + ' message(s) — see Communication for delivery status', 'info'); }); }

/* ---------------- attendance ---------------- */
const _ATT = { P: 'Present', A: 'Absent', L: 'Late', E: 'Leave' };
function loadAttendance() {
  const bid = $('#attBatch').value; const box = $('#attList'); if (!bid) { box.innerHTML = ''; return; }
  const students = DB.students.filter(s => s.batch === bid && !['Suspended', 'Dropped'].includes(s.status));
  if (!students.length) { box.innerHTML = `<div class="empty">${I.student}<div>No students in this batch</div></div>`; return; }
  attState = { batch: bid, marks: {} }; students.forEach(s => attState.marks[s.id] = 'P');
  const render = () => {
    const counts = { P: 0, A: 0, L: 0, E: 0 }; students.forEach(s => counts[attState.marks[s.id]]++);
    box.innerHTML = `<div style="display:flex;gap:9px;margin:14px 0;flex-wrap:wrap"><span class="badge b-green">Present ${counts.P}</span><span class="badge b-red">Absent ${counts.A}</span><span class="badge b-amber">Late ${counts.L}</span><span class="badge b-blue">Leave ${counts.E}</span><div class="spacer" style="flex:1"></div>
      <button class="btn btn-ghost btn-sm" onclick="markAll('P')">All Present</button><button class="btn btn-primary btn-sm" onclick="saveAttendance('${bid}')">${I.check} Save Attendance</button></div>
      <div class="tbl-wrap"><table><thead><tr><th>Student</th><th>ID</th><th style="text-align:right">Status</th></tr></thead><tbody>
      ${students.map(s => `<tr><td><div class="cell-user">${avatarEl(s.name, 30)}<span style="font-weight:600">${s.name}</span></div></td><td style="color:var(--text2)">${s.id}</td><td><div style="display:flex;gap:5px;justify-content:flex-end">${[['P', 'Present', 'b-green'], ['A', 'Absent', 'b-red'], ['L', 'Late', 'b-amber'], ['E', 'Leave', 'b-blue']].map(([k, l, c]) => `<button onclick="setMark('${s.id}','${k}')" class="badge ${attState.marks[s.id] === k ? c : 'b-gray'}" style="cursor:pointer;border:none;opacity:${attState.marks[s.id] === k ? 1 : .55}">${l}</button>`).join('')}</div></td></tr>`).join('')}
      </tbody></table></div>`;
  };
  window._attRender = render; render();
}
function saveAttendance(bid) {
  const marks = {}; Object.entries(attState.marks).forEach(([k, v]) => marks[k] = _ATT[v]);
  act(async () => api('mark_attendance', { batch: bid, on: $('#attDate').value, marks }), 'Attendance saved', 'Student attendance percentages recalculated on the server');
}

/* ---------------- exams ---------------- */
function loadMarks() {
  const bid = $('#exBatch').value; const box = $('#marksList'); if (!bid) { box.innerHTML = ''; return; }
  const students = DB.students.filter(s => s.batch === bid && !['Suspended', 'Dropped'].includes(s.status));
  if (!students.length) { box.innerHTML = `<div class="empty">${I.student}<div>No students</div></div>`; return; }
  box.innerHTML = `<div style="display:flex;justify-content:flex-end;gap:8px;margin:14px 0"><button class="btn btn-primary btn-sm" onclick="publishMarks('${bid}')">${I.check} Publish Results</button></div>
    <div class="tbl-wrap"><table><thead><tr><th>Student</th><th>ID</th><th style="width:140px">Marks</th><th>Grade</th><th>Result</th></tr></thead><tbody>
    ${students.map(s => `<tr><td><div class="cell-user">${avatarEl(s.name, 30)}<span style="font-weight:600">${s.name}</span></div></td><td style="color:var(--text2)">${s.id}</td>
      <td><input type="number" class="mk" data-id="${s.id}" min="0" style="width:90px;padding:6px 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text)" oninput="gradeCell(this)"></td><td class="gr-${s.id}">—</td><td class="rs-${s.id}">—</td></tr>`).join('')}</tbody></table></div>
    <div style="font-size:12px;color:var(--text2);margin-top:8px">Grade and pass/fail shown here are a preview. The server recalculates both from your Institute Settings when results are published, and published results can't be edited.</div>`;
}
function publishMarks(bid) {
  const max = +$('#exMax').value || 100, name = $('#exName').value, marks = {}; let bad = false;
  $$('.mk').forEach(i => { if (i.value === '') return; const v = +i.value; if (v < 0 || v > max) bad = true; marks[i.dataset.id] = v; });
  if (bad) return toast('Invalid marks', 'Marks must be between 0 and ' + max, 'err');
  if (!Object.keys(marks).length) return toast('No marks entered', '', 'err');
  act(() => api('publish_marks', { batch: bid, exam_name: name, max_marks: max, marks }), 'Results published', Object.keys(marks).length + ' marks saved');
}
function autoFillMarks() { }

/* ---------------- student actions ---------------- */
function openStudentActions(ev, id) {
  popMenu(ev, `<button class="menu-item" onclick="closeMenus();formTransfer('${id}')">${I.batch} Transfer to another batch</button>
  <button class="menu-item" onclick="closeMenus();setStatus('${id}','On Leave')">${I.attendance} Mark On Leave</button>
  <button class="menu-item" onclick="closeMenus();toggleSuspend('${id}')">${I.x} Suspend / Reactivate</button>
  <button class="menu-item" onclick="closeMenus();setStatus('${id}','Completed')">${I.check} Mark Course Completed</button>
  <button class="menu-item" onclick="closeMenus();window.print()">${I.report} Print Profile</button>`, 240);
}
function setStatus(id, st) { act(() => api('set_student_status', { student: id, status: st }), 'Status updated', st); }
function toggleSuspend(id) { const s = DB.students.find(x => x.id === id); setStatus(id, s.status === 'Suspended' ? 'Active' : 'Suspended'); }
function formTransfer(id) {
  const s = DB.students.find(x => x.id === id);
  openModal(`<div class="modal-head"><h3>Transfer ${s.name}</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="field"><label>New batch (also changes branch if the batch is in another branch)</label><select id="trBatch">${DB.batches.filter(b => b.status !== 'Completed' && b.id !== s.batch).map(b => `<option value="${b.id}">${b.name} · ${b.courseName} · ${branchName(b.branch)}</option>`).join('')}</select></div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="doTransfer('${id}')">Transfer</button></div>`);
}
function doTransfer(id) { const b = $('#trBatch').value; act(async () => { await api('transfer_student', { student: id, batch: b }); closeModal(); }, 'Student transferred', ''); }

/* student detail: real attendance / documents / communication / placement / timeline tabs */
const _viewStudentDetail0 = viewStudentDetail;
viewStudentDetail = function (v) {
  _viewStudentDetail0(v);
  if ([4, 5, 6, 7, 8].includes(stuTab)) {
    const body = $$('#view .card > .card-body').pop(); if (!body) return;
    const s = DB.students.find(x => x.id === STATE.params.id); if (!s) return;
    body.innerHTML = '<div class="empty">Loading…</div>';
    api('student_detail', { student: s.id }, { quiet: true }).then(d => {
      const tx = DB.feeTxns.filter(f => f.student === s.id);
      let h = '';
      if (stuTab === 4) h = `<div class="card"><div class="card-head"><h3>Attendance Record</h3><span class="badge ${s.attendance < (DB.settings.attendanceThreshold || 75) ? 'b-amber' : 'b-green'}">${s.attendance}% overall</span></div><div class="card-body">${d.attendance.length ? `<div style="display:flex;flex-wrap:wrap;gap:6px">${d.attendance.map(a => `<span class="badge ${{ Present: 'b-green', Absent: 'b-red', Late: 'b-amber', Leave: 'b-blue' }[a.status]}" title="${a.status}">${fmtDate(a.date).slice(0, 6)} · ${a.status[0]}</span>`).join('')}</div><div style="font-size:12px;color:var(--text2);margin-top:10px">Last ${d.attendance.length} sessions. Leave days are excluded from the percentage.</div>` : '<div class="empty">No attendance marked yet</div>'}</div></div>`;
      if (stuTab === 5) h = `<div class="card"><div class="card-head"><h3>Documents</h3></div><div class="card-body">${d.documents.length ? `<div class="grid-3">${d.documents.map(x => `<div style="border:1px solid var(--border);border-radius:9px;padding:13px;display:flex;align-items:center;gap:10px"><div style="flex:1"><div style="font-weight:600;font-size:13px">${x.document_type}</div><div style="font-size:11.5px;color:${x.verified ? 'var(--success)' : 'var(--warning)'}">${x.verified ? 'Verified' : 'Not verified'}</div></div><a class="btn btn-ghost btn-sm" href="${x.file}" target="_blank" rel="noopener">View</a></div>`).join('')}</div>` : '<div class="empty">No documents on file</div>'}</div></div>`;
      if (stuTab === 6) h = `<div class="card"><div class="card-head"><h3>Communication History</h3><button class="btn btn-ghost btn-sm" onclick="formMessage('${s.id}')">${I.plus} New message</button></div><div class="mini-list">${d.comms.map(c => `<div class="mini-row"><span class="badge b-gray">${c.channel}</span><div style="flex:1"><div class="mt" style="font-size:12.5px">${(c.message || '').slice(0, 90)}</div><div class="ms">${c.creation.slice(0, 16)} · ${c.status}</div></div></div>`).join('') || '<div class="empty" style="padding:20px">No messages yet</div>'}</div></div>`;
      if (stuTab === 7) h = `<div class="card"><div class="card-head"><h3>Placement &amp; Internship</h3></div><div class="mini-list">${d.placements.map(p => `<div class="mini-row"><div style="flex:1"><div class="mt">${p.employer}</div><div class="ms">${p.job_title || ''}${p.package ? ' · ₹' + p.package : ''}</div></div>${statusBadge(p.stage)}</div>`).join('') || `<div class="empty" style="padding:20px">${s.status === 'Completed' ? 'No placement records yet' : 'Placements open after course completion (internships excepted)'}</div>`}</div></div>`;
      if (stuTab === 8) h = `<div class="card"><div class="card-head"><h3>Activity Timeline</h3></div><div class="mini-list">${[['Admitted to ' + s.courseName, s.admitDate], ['Placed in batch ' + s.batchName, s.admitDate], ...tx.map(f => ['Payment ' + fmtINR(f.amount) + ' received (' + f.id + ')', f.date])].sort((a, b) => (b[1] || '').localeCompare(a[1] || '')).map(t => `<div class="mini-row"><div class="ni b-blue" style="width:30px;height:30px;border-radius:8px;display:flex;align-items:center;justify-content:center">${I.check}</div><div style="flex:1"><div class="mt" style="font-size:12.5px">${t[0]}</div><div class="ms">${fmtDate(t[1])}</div></div></div>`).join('')}</div></div>`;
      body.innerHTML = h;
    });
  }
};
function formMessage(sid) {
  openModal(`<div class="modal-head"><h3>New message</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid">
  <div class="field"><label>Channel</label><select id="msgCh"><option>Email</option><option>SMS</option><option>WhatsApp</option><option>In-app</option></select></div>
  <div class="field fg-full"><label>Message</label><textarea id="msgBody" rows="4"></textarea></div></div>
  <div style="font-size:12px;color:var(--text2);margin-top:8px">Delivery is attempted only through a configured provider; the log shows the true status.</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="sendMsg('${sid}')">Send</button></div>`);
}
function sendMsg(sid) { const m = $('#msgBody').value.trim(); if (!m) return toast('Enter a message', '', 'err'); const ch = $('#msgCh').value; act(async () => { await api('send_message', { student: sid, channel: ch, message: m }); closeModal(); }, 'Message queued', 'Check delivery status in Communication'); }

/* ---------------- CSV export (real, client-side, only what the user may already see) ---------------- */
function downloadCSV(name, rows) {
  const esc = v => { v = v == null ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const blob = new Blob([rows.map(r => r.map(esc).join(',')).join('\n')], { type: 'text/csv' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name + '-' + today() + '.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function exportStudentsCSV() { downloadCSV('students', [['ID', 'Name', 'Mobile', 'Email', 'Course', 'Batch', 'Branch', 'Status', 'Attendance %', 'Total Fee', 'Paid', 'Balance']].concat(DB.students.filter(inBranch).map(s => [s.id, s.name, s.mobile, s.email, s.courseName, s.batchName, branchName(s.branch), s.status, s.attendance, s.totalFee, s.paid, s.totalFee - s.paid]))); }
function exportLedgerCSV() { downloadCSV('receipts', [['Receipt', 'Date', 'Student', 'Amount', 'Mode', 'Type', 'Branch']].concat(DB.feeTxns.filter(inBranch).map(f => [f.id, f.date, f.studentName, f.amount, f.mode, f.type, branchName(f.branch)]))); }

/* ---------------- inventory / placements / materials / exams / certificates ---------------- */
function formInventory() {
  openModal(`<div class="modal-head"><h3>Add inventory item</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fInv">
  ${field('Item name', 'name', { req: true })}${field('Type', 'type', { type: 'select', options: [{ v: 'ASSET', l: 'Asset' }, { v: 'CONS', l: 'Consumable' }] })}${field('Category', 'category')}${field('Opening stock', 'stock', { type: 'number', value: '0' })}${field('Reorder level', 'reorder', { type: 'number', value: '0' })}${field('Unit value (₹)', 'value', { type: 'number' })}${field('Branch', 'branch', { type: 'select', options: branchOptions() })}</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveInventory()">${I.check} Add</button></div>`);
}
function saveInventory() { const d = readForm($('#fInv')); if (!d) return toast('Check the form', 'Fill required fields', 'err'); act(async () => { await api('save_inventory_item', { data: { item_name: d.name, item_type: d.type, category: d.category, stock: +d.stock || 0, reorder_level: +d.reorder || 0, unit_value: +d.value || 0, branch: d.branch } }); closeModal(); }, 'Item added', d.name); }
function formEmployer() {
  openModal(`<div class="modal-head"><h3>Add partner employer</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fEmpl">${field('Company', 'name', { req: true })}${field('Industry', 'industry')}${field('Contact person', 'contact')}${field('Phone', 'phone')}</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveEmployerForm()">${I.check} Add</button></div>`);
}
function saveEmployerForm() { const d = readForm($('#fEmpl')); if (!d) return toast('Check the form', 'Fill required fields', 'err'); act(async () => { await api('save_employer', { data: { employer_name: d.name, industry: d.industry, contact_person: d.contact, phone: d.phone } }); closeModal(); }, 'Employer added', d.name); }
function formPlacement() {
  if (!DB.employers.length) return toast('Add an employer first', 'Partner employers are needed before recording a placement.', 'info');
  const done = DB.students.filter(inBranch);
  openModal(`<div class="modal-head"><h3>Record placement / internship</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fPl">
  ${field('Student', 'student', { type: 'select', req: true, options: done.map(s => ({ v: s.id, l: s.name + ' · ' + s.id + (s.status === 'Completed' ? '' : ' (not completed)') })) })}
  ${field('Employer', 'employer', { type: 'select', req: true, options: DB.employers.map(e => ({ v: e.id, l: e.name })) })}
  ${field('Job title', 'job')}${field('Stage', 'stage', { type: 'select', options: ['Applied', 'Shortlisted', 'Interview Scheduled', 'Offer Received', 'Placed', 'Rejected'] })}
  ${field('Package (₹ per year)', 'package', { type: 'number' })}${field('Internship?', 'internship', { type: 'select', options: [{ v: '0', l: 'No — job placement' }, { v: '1', l: 'Yes — internship' }] })}</div>
  <div style="font-size:12px;color:var(--text2);margin-top:8px">The server only accepts job placements for students who completed their course.</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="savePl()">${I.check} Save</button></div>`);
}
function savePl() { const d = readForm($('#fPl')); if (!d) return toast('Check the form', 'Fill required fields', 'err'); act(async () => { await api('save_placement', { data: { student: d.student, employer: d.employer, job_title: d.job, stage: d.stage, package: +d.package || 0, internship: +d.internship } }); closeModal(); }, 'Saved', ''); }
function formExam() {
  const B = DB.batches.filter(inBranch).filter(b => b.status !== 'Upcoming');
  openModal(`<div class="modal-head"><h3>Schedule examination</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fEx">
  ${field('Batch', 'batch', { type: 'select', req: true, options: B.map(b => ({ v: b.id, l: b.name })) })}${field('Exam name', 'name', { type: 'select', options: ['Module 1 Test', 'Mid-Term', 'Practical', 'Final Exam'] })}${field('Max marks', 'max', { type: 'number', value: '100' })}${field('Date', 'date', { type: 'date', value: today() })}</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveExamForm()">${I.check} Schedule</button></div>`);
}
function saveExamForm() { const d = readForm($('#fEx')); if (!d) return toast('Check the form', 'Fill required fields', 'err'); act(async () => { await api('create_exam', { batch: d.batch, exam_name: d.name, max_marks: +d.max, exam_date: d.date }); closeModal(); }, 'Exam scheduled', d.name); }
function formMaterial() {
  openModal(`<div class="modal-head"><h3>Add learning material</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fMat">
  ${field('Title', 'title', { req: true })}${field('Course', 'course', { type: 'select', req: true, options: courseOptions() })}${field('Type', 'type', { type: 'select', options: ['PDF', 'Video', 'Link', 'Quiz', 'Notes'] })}${field('Link (video / external)', 'url')}
  <div class="field fg-full"><label>File (optional)</label><input type="file" id="matFile"></div></div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveMat()">${I.check} Save</button></div>`);
}
async function saveMat() {
  const d = readForm($('#fMat')); if (!d) return toast('Check the form', 'Fill required fields', 'err');
  const f = $('#matFile').files[0]; let url = null; if (f) { try { url = await uploadFile(f); } catch (e) { return; } }
  act(async () => { await api('save_material', { data: { title: d.title, course: d.course, material_type: d.type, url: d.url, file: url } }); closeModal(); }, 'Material added', d.title);
}
function genCert() {
  const id = $('#certStu').value; if (!id) return toast('Select a student', '', 'err'); const type = $('#certType').value;
  act(async () => api('issue_certificate', { student: id, certificate_type: type }), 'Certificate issued', 'Number generated by the server').then(r => { if (r) window.open('/api/method/frappe.utils.print_format.download_pdf?doctype=Institute%20Certificate&name=' + encodeURIComponent(r.name) + '&format=Institute%20Certificate', '_blank'); });
}
async function verifyCert() {
  const n = $('#certVerify').value.trim(); if (!n) return;
  const r = await api('verify_certificate', { number: n }, { quiet: true }).catch(() => null);
  $('#verifyResult').innerHTML = !r ? '<div class="empty">Could not verify</div>' : !r.student_name ? `<div class="card" style="background:rgba(220,38,38,.08);border-color:var(--error)"><div class="card-body" style="padding:13px;color:var(--error);font-weight:600">No certificate found with this number.</div></div>` :
    `<div class="card" style="background:${r.valid ? 'rgba(22,163,74,.08)' : 'rgba(220,38,38,.08)'};border-color:${r.valid ? 'var(--success)' : 'var(--error)'}"><div class="card-body" style="padding:13px"><div style="font-weight:700;color:${r.valid ? 'var(--success)' : 'var(--error)'}">${r.valid ? 'Valid certificate' : 'Certificate ' + r.status}</div><div style="margin-top:6px;font-size:13px">${r.student_name} · ${r.course}<br><span style="color:var(--text2)">${r.type} · issued ${fmtDate(r.issued)}</span></div></div></div>`;
}

/* ---------------- settings / integrations ---------------- */
function saveSettingsForm() { const g = n => $(`[name=${n}]`).value; act(() => api('save_settings', { data: { institute_name: g('iname'), contact_email: g('iemail'), contact_phone: g('iphone'), current_academic_year: g('ay'), attendance_threshold: +g('att'), overdue_after_days: +g('od') } }), 'Settings saved', ''); }
function formBranch() {
  openModal(`<div class="modal-head"><h3>Add branch</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><div class="form-grid" id="fBr">${field('Branch name', 'name', { req: true })}${field('Branch code', 'code', { req: true, ph: 'e.g. PKD' })}${field('City', 'city')}${field('Manager', 'manager')}${field('Phone', 'phone')}</div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveBr()">${I.check} Add</button></div>`);
}
function saveBr() { const d = readForm($('#fBr')); if (!d) return toast('Check the form', 'Fill required fields', 'err'); act(async () => { await api('save_branch', { data: { branch_name: d.name, branch_code: d.code.toUpperCase(), city: d.city, manager_name: d.manager, phone: d.phone } }); closeModal(); }, 'Branch added', d.name); }
function formIntegration(name) {
  const x = DB.integrations.find(i => i.name === name);
  openModal(`<div class="modal-head"><h3>${x.name}</h3><button class="icon-btn" onclick="closeModal()">${I.x}</button></div><div class="modal-body"><p style="color:var(--text2)">${x.description || ''}</p>
  <p style="font-size:12.5px;margin-top:10px">Status: <b>${x.status}</b>. Credentials and API keys are <b>never stored here</b>. Configure them in Frappe (Desk → relevant settings) or in the server's site config, then mark the integration enabled after a successful test.</p>
  <div class="field" style="margin-top:12px"><label>Notes (non-secret)</label><textarea id="intNotes" rows="3"></textarea></div></div>
  <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Close</button><button class="btn btn-primary" onclick="saveInt('${name}')">Save notes</button></div>`);
}
function saveInt(name) { act(async () => { await api('save_integration', { name, enabled: 0, notes: $('#intNotes').value }); closeModal(); }, 'Saved', ''); }
function viewIntegrations(v) {
  v.innerHTML = `<div class="page">${pageHead('Integrations', 'Honest status of every connection. Nothing is shown as connected unless it has been configured and tested.')}
  <div class="kpi-grid" style="grid-template-columns:repeat(auto-fill,minmax(290px,1fr))">${DB.integrations.map(x => {
    const ok = x.status === 'Connected';
    return `<div class="card"><div class="card-body"><div style="display:flex;align-items:center;gap:11px;margin-bottom:10px"><div class="ni ${ok ? 'b-green' : 'b-gray'}" style="width:40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center">${I.integ}</div><div style="flex:1"><div style="font-weight:700;font-size:13.5px">${x.name}</div><div style="font-size:11.5px;color:var(--text2)">${x.description || x.category || ''}</div></div></div>
    <div style="display:flex;align-items:center;justify-content:space-between"><span class="badge ${ok ? 'b-green' : 'b-gray'}">${ok ? '● Connected' : x.status}</span><button class="btn btn-ghost btn-sm" onclick="formIntegration('${x.name.replace(/'/g, "\\'")}')">Details</button></div></div></div>`;
  }).join('')}</div></div>`;
}
function viewSettings(v) {
  const S = DB.settings, canEdit = ['Institute Admin', 'Director'].includes(ME.role);
  v.innerHTML = `<div class="page">${pageHead('Settings &amp; Administration', 'Institute configuration and branches. Users and roles are managed in Frappe (Desk → Users).')}
  <div class="grid-2" style="margin-bottom:16px">
    <div class="card"><div class="card-head"><h3>Institute Profile</h3></div><div class="card-body"><div class="form-grid">
      ${field('Institute Name', 'iname', { value: S.name })}${field('Contact Email', 'iemail', { value: S.email })}${field('Phone', 'iphone', { value: S.phone })}
      ${field('Academic Year', 'ay', { type: 'select', options: DB.academicYears, value: S.academicYear })}${field('Low-attendance threshold (%)', 'att', { type: 'number', value: S.attendanceThreshold })}${field('Fee overdue after (days)', 'od', { type: 'number', value: S.overdueDays })}
    </div>${canEdit ? `<button class="btn btn-primary btn-sm" style="margin-top:14px" onclick="saveSettingsForm()">${I.check} Save Changes</button>` : '<div style="margin-top:12px;color:var(--text2);font-size:12px">Only an Institute Admin or Director can change settings.</div>'}</div></div>
    <div class="card"><div class="card-head"><h3>Branches</h3>${canEdit ? `<button class="btn btn-ghost btn-sm" onclick="formBranch()">${I.plus} Add</button>` : ''}</div><div class="mini-list">
      ${DB.branches.map(b => `<div class="mini-row"><div class="ni b-blue" style="width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center">${I.batch}</div><div style="flex:1"><div class="mt">${b.name}</div><div class="ms">${b.code} · ${b.city || ''}${b.manager ? ' · ' + b.manager : ''}</div></div><span class="badge ${b.enabled ? 'b-green' : 'b-gray'}">${b.enabled ? 'Active' : 'Disabled'}</span></div>`).join('') || '<div class="empty" style="padding:20px">No branches yet</div>'}</div></div>
  </div>
  <div class="grid-2"><div class="card"><div class="card-head"><h3>Appearance</h3></div><div class="card-body"><div style="display:flex;align-items:center;justify-content:space-between;padding:8px 0"><div><div style="font-weight:600">Dark mode</div><div style="font-size:12px;color:var(--text2)">Switch the workspace theme</div></div><button class="btn btn-ghost btn-sm" onclick="toggleTheme()">Toggle</button></div></div></div>
  <div class="card"><div class="card-head"><h3>Administration</h3></div><div class="card-body"><div style="font-size:12.5px;color:var(--text2);margin-bottom:10px">Roles, branch access (User Permissions), print formats and reports live in Frappe Desk.</div><button class="btn btn-ghost btn-sm" onclick="location.href='/app/institute-erp'">Open Desk workspace</button></div></div></div></div>`;
}

/* ---------------- views with real data ---------------- */
function viewLMS(v) {
  const C = DB.courses; const mats = DB.materials, prog = DB.stats.courseProgress || {};
  v.innerHTML = `<div class="page">${pageHead('Learning Management', 'Course materials and assignments. Progress is the share of the batch calendar elapsed, not a quiz score.', ['Institute Admin', 'Institute Trainer', 'Trainer', 'Principal', 'Director'].includes(ME.role) ? `<button class="btn btn-primary btn-sm" onclick="formMaterial()">${I.plus} Add Material</button>` : '')}
  <div class="grid-3">${C.map(c => { const m = mats.filter(x => x.course === c.id), p = prog[c.id]; return `<div class="card"><div class="card-head"><h3 style="font-size:13.5px">${c.name}</h3></div><div class="card-body">
    <div style="display:flex;gap:7px;margin-bottom:12px;flex-wrap:wrap">${['Video', 'PDF', 'Link', 'Quiz', 'Notes'].map(t => { const n = m.filter(x => x.type === t).length; return n ? `<span class="badge b-gray">${n} ${t}</span>` : ''; }).join('') || '<span class="badge b-gray">No materials yet</span>'}</div>
    ${p != null ? `<div style="font-size:12px;color:var(--text2);margin-bottom:5px">Running batch calendar</div><div class="progress"><i style="width:${p}%"></i></div><div style="margin-top:6px;font-size:12px;font-weight:600">${p}% elapsed</div>` : '<div style="font-size:12px;color:var(--text2)">No running batch</div>'}
    <div style="margin-top:10px">${m.slice(0, 4).map(x => `<div style="font-size:12.5px;margin:3px 0">${x.file || x.url ? `<a class="linklike" href="${x.file || x.url}" target="_blank" rel="noopener">${x.title}</a>` : x.title}</div>`).join('')}</div></div></div>`; }).join('') || '<div class="empty">No courses yet</div>'}</div>
  <div class="card" style="margin-top:16px"><div class="card-head"><h3>Assignments</h3></div><div class="mini-list">${DB.assignments.map(a => `<div class="mini-row"><div class="ni b-blue" style="width:32px;height:32px;border-radius:8px;display:flex;align-items:center;justify-content:center">${I.lms}</div><div style="flex:1"><div class="mt">${a.title}</div><div class="ms">Due ${fmtDate(a.due)} · ${a.submissions} submitted</div></div>${a.grading ? `<span class="badge b-amber">${a.grading} to grade</span>` : ''}</div>`).join('') || '<div class="empty" style="padding:20px">No assignments yet</div>'}</div></div></div>`;
}
function viewExams(v) {
  const B = DB.batches.filter(inBranch).filter(b => b.status !== 'Upcoming'), st = DB.stats;
  v.innerHTML = `<div class="page">${pageHead('Examinations &amp; Results', 'Enter marks and publish. Published results are locked; grade and pass/fail are computed on the server.', `<button class="btn btn-primary btn-sm" onclick="formExam()">${I.plus} Schedule Exam</button>`)}
  <div class="kpi-grid"><div class="card kpi"><div class="kl"><span class="ki b-blue">${I.exam}</span>Scheduled Exams</div><div class="kv">${st.examsScheduled}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-amber">${I.exam}</span>Awaiting Marks</div><div class="kv">${st.pendingMarks}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-green">${I.check}</span>Published Exams</div><div class="kv">${st.publishedExams}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-teal">${I.report}</span>Pass Rate</div><div class="kv">${st.publishedExams ? st.passRate + '%' : '—'}</div></div></div>
  <div class="card"><div class="card-head"><h3>Marks Entry</h3></div><div class="card-body"><div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin-bottom:6px">
    <div class="field" style="flex:1;min-width:220px"><label>Select Batch</label><select id="exBatch" onchange="loadMarks()"><option value="">Choose batch…</option>${B.map(b => `<option value="${b.id}">${b.name} · ${b.courseName}</option>`).join('')}</select></div>
    <div class="field" style="min-width:180px"><label>Examination</label><select id="exName"><option>Module 1 Test</option><option>Mid-Term</option><option>Practical</option><option>Final Exam</option></select></div>
    <div class="field" style="min-width:120px"><label>Max Marks</label><input type="number" id="exMax" value="100"></div></div><div id="marksList"></div></div></div></div>`;
}
function viewAttendanceKPIs() { return ''; }
function viewAccounts(v) {
  clearCharts(); const F = DB.feeTxns.filter(inBranch), income = F.reduce((a, f) => a + f.amount, 0), st = DB.stats;
  const exp = (st.monthlyExpenses || []).reduce((a, b) => a + b, 0), hasExp = exp > 0;
  const byType = {}; F.forEach(f => byType[f.type] = (byType[f.type] || 0) + f.amount);
  v.innerHTML = `<div class="page">${pageHead('Accounts &amp; Finance', 'Receipts come from this module. Expenses are read from your ERPNext ledger (GL Entry) for the last 6 months.', `<button class="btn btn-ghost btn-sm" onclick="exportLedgerCSV()">Export Receipts (CSV)</button>`)}
  <div class="kpi-grid"><div class="card kpi"><div class="kl"><span class="ki b-green">${I.accounts}</span>Total Income</div><div class="kv">${fmtK(income)}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-amber">${I.accounts}</span>Expenses (6 mo)</div><div class="kv">${hasExp ? fmtK(exp) : '—'}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-blue">${I.rupee}</span>Collected (6 mo)</div><div class="kv">${fmtK(st.monthlyCollection.reduce((a, b) => a + b, 0))}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-teal">${I.report}</span>Net (6 mo)</div><div class="kv">${hasExp ? fmtK(st.monthlyCollection.reduce((a, b) => a + b, 0) - exp) : '—'}</div></div></div>
  ${hasExp ? '' : `<div class="card" style="margin-bottom:16px;background:var(--blue-soft);border-color:var(--blue)"><div class="card-body" style="padding:13px;font-size:12.5px;color:var(--blue)">No expense postings were found for this company. Book expenses in ERPNext (Journal Entry / Purchase Invoice) and they will appear here. Nothing is estimated.</div></div>`}
  <div class="grid-2" style="margin-bottom:16px"><div class="card"><div class="card-head"><h3>Collections vs Expenses</h3></div><div class="card-body"><div class="chart-wrap"><canvas id="chFin"></canvas></div></div></div>
  <div class="card"><div class="card-head"><h3>Receipts by Type</h3></div><div class="card-body"><div class="chart-wrap"><canvas id="chSrc"></canvas></div></div></div></div>
  <div class="card"><div class="card-head"><h3>Expense Breakdown (12 mo, by ledger account)</h3></div><div class="mini-list">${(st.expenseBreakdown || []).map(e => `<div class="mini-row"><div style="flex:1"><div class="mt">${e.name}</div></div><b>${fmtK(e.amount)}</b></div>`).join('') || '<div class="empty" style="padding:20px">No expense data</div>'}</div></div></div>`;
  setTimeout(() => {
    makeChart('chFin', { type: 'bar', data: { labels: st.months, datasets: [{ label: 'Collected', data: st.monthlyCollection, backgroundColor: CGREEN, borderRadius: 5 }, { label: 'Expenses', data: st.monthlyExpenses, backgroundColor: CAMBER, borderRadius: 5 }] }, options: { plugins: { legend: { position: 'bottom' } }, scales: { y: { grid: { color: gridColor() } }, x: { grid: { display: false } } } } });
    makeChart('chSrc', { type: 'doughnut', data: { labels: Object.keys(byType), datasets: [{ data: Object.values(byType), backgroundColor: [CBLUE, CTEAL, CNAVY, CAMBER, CGREEN] }] }, options: { cutout: '62%', plugins: { legend: { position: 'bottom' } } } });
  }, 30);
}
function viewPlacements(v) {
  clearCharts(); const P = DB.placements.filter(inBranch), eligible = DB.students.filter(inBranch).filter(s => s.status === 'Completed');
  const placed = new Set(P.filter(p => p.stage === 'Placed').map(p => p.student)).size;
  v.innerHTML = `<div class="page">${pageHead('Placements &amp; Internships', 'Employers and placement tracking from real records.', `<button class="btn btn-ghost btn-sm" onclick="formEmployer()">${I.plus} Employer</button><button class="btn btn-primary btn-sm" onclick="formPlacement()">${I.plus} Record Placement</button>`)}
  <div class="kpi-grid"><div class="card kpi"><div class="kl"><span class="ki b-blue">${I.student}</span>Eligible (completed)</div><div class="kv">${eligible.length}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-green">${I.check}</span>Placed</div><div class="kv">${placed}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-teal">${I.report}</span>Placement %</div><div class="kv">${eligible.length ? Math.round(placed / eligible.length * 100) + '%' : '—'}</div></div>
  <div class="card kpi"><div class="kl"><span class="ki b-amber">${I.placement}</span>Partner Employers</div><div class="kv">${DB.employers.length}</div></div></div>
  <div class="grid-2"><div class="card"><div class="card-head"><h3>Partner Employers</h3></div><div class="tbl-wrap"><table><thead><tr><th>Company</th><th>Industry</th><th>Contact</th><th>Status</th></tr></thead><tbody>${DB.employers.map(e => `<tr><td><b>${e.name}</b></td><td>${e.industry}</td><td>${e.contact} ${e.phone}</td><td>${statusBadge(e.status)}</td></tr>`).join('') || '<tr><td colspan="4"><div class="empty">No employers yet</div></td></tr>'}</tbody></table></div></div>
  <div class="card"><div class="card-head"><h3>Placement Pipeline</h3></div><div class="mini-list">${['Applied', 'Shortlisted', 'Interview Scheduled', 'Offer Received', 'Placed'].map((st, i) => `<div class="mini-row"><div style="width:30px;height:30px;border-radius:50%;background:var(--blue-soft);color:var(--blue);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px">${i + 1}</div><div style="flex:1"><div class="mt">${st}</div></div><span class="badge b-blue">${P.filter(p => p.stage === st).length}</span></div>`).join('')}</div></div></div></div>`;
}
function viewCommunication(v) {
  const L = DB.comms;
  v.innerHTML = `<div class="page">${pageHead('Communication Centre', 'Every message and its true delivery status. Messages only leave through a configured provider.', `<button class="btn btn-primary btn-sm" onclick="sendReminders()">${I.fee} Fee reminders</button>`)}
  <div class="card"><div class="tbl-wrap"><table><thead><tr><th>When</th><th>Channel</th><th>To</th><th>Message</th><th>Status</th></tr></thead><tbody>${L.map(c => {
    const s = DB.students.find(x => x.id === c.student); const col = c.status === 'Sent' ? 'b-green' : c.status === 'Failed' ? 'b-red' : c.status === 'Queued' ? 'b-amber' : 'b-gray';
    return `<tr><td style="white-space:nowrap">${(c.when || '').slice(0, 16)}</td><td><span class="badge b-gray">${c.channel}</span></td><td>${s ? s.name : c.mobile || ''}</td><td style="max-width:380px">${(c.message || '').slice(0, 120)}</td><td><span class="badge ${col}">${c.status}</span></td></tr>`;
  }).join('') || '<tr><td colspan="5"><div class="empty">No messages yet</div></td></tr>'}</tbody></table></div></div>
  <div class="card" style="margin-top:16px;background:var(--blue-soft);border-color:var(--blue)"><div class="card-body" style="padding:13px;font-size:12.5px;color:var(--blue)">"Provider Not Configured" means the message was logged but not sent. Configure Email (Email Account), SMS (SMS Settings) or a WhatsApp Business provider to enable delivery.</div></div></div>`;
}
function viewCertificates(v) {
  const completed = DB.students.filter(inBranch).filter(s => s.status === 'Completed'), C = DB.certificates.filter(inBranch);
  v.innerHTML = `<div class="page">${pageHead('Certificates', 'Issued only to students who completed their course. Numbers and verification are server-generated.')}
  <div class="grid-2" style="margin-bottom:16px"><div class="card"><div class="card-head"><h3>Issue Certificate</h3></div><div class="card-body">
    <div class="field" style="margin-bottom:12px"><label>Eligible Student</label><select id="certStu"><option value="">Select completed student…</option>${completed.map(s => `<option value="${s.id}">${s.name} · ${s.courseName}</option>`).join('')}</select></div>
    <div class="field" style="margin-bottom:12px"><label>Certificate Type</label><select id="certType"><option>Course Completion</option><option>Training Completion</option><option>Participation</option><option>Achievement</option></select></div>
    <button class="btn btn-primary" style="width:100%;justify-content:center" onclick="genCert()">${I.cert} Generate Certificate</button>
    <div style="font-size:12px;color:var(--text2);margin-top:8px">The server blocks issue if fees are outstanding (unless an Institute Admin) or a Final Exam was failed.</div></div></div>
  <div class="card"><div class="card-head"><h3>Verify Certificate</h3></div><div class="card-body"><div class="field" style="margin-bottom:12px"><label>Certificate Number</label><input id="certVerify" placeholder="e.g. HSI-2026-0001"></div><button class="btn btn-ghost" style="width:100%;justify-content:center;margin-bottom:12px" onclick="verifyCert()">${I.check} Verify</button><div id="verifyResult"></div></div></div></div>
  <div class="card"><div class="card-head"><h3>Issued Certificates</h3></div><div class="tbl-wrap"><table><thead><tr><th>Cert No.</th><th>Student</th><th>Course</th><th>Type</th><th>Issued</th><th>Status</th><th></th></tr></thead><tbody>
  ${C.map(c => `<tr><td><b>${c.id}</b></td><td>${c.studentName}</td><td>${c.courseName}</td><td>${c.type}</td><td>${fmtDate(c.issued)}</td><td>${statusBadge(c.status === 'Valid' ? 'Active' : 'Suspended').replace(/>(Active|Suspended)</, '>' + c.status + '<')}</td><td><a class="linklike" target="_blank" rel="noopener" href="/api/method/frappe.utils.print_format.download_pdf?doctype=Institute%20Certificate&name=${encodeURIComponent(c.id)}&format=Institute%20Certificate">PDF</a></td></tr>`).join('') || '<tr><td colspan="7"><div class="empty">No certificates issued yet</div></td></tr>'}</tbody></table></div></div></div>`;
}
function viewReports(v) {
  clearCharts(); const a = agg(), st = DB.stats;
  const REP = ['Outstanding Fees', 'Collection Summary', 'Admission Conversion', 'Counsellor Performance', 'Course Popularity', 'Attendance Shortage', 'Branch Comparison', 'Placement Outcomes'];
  v.innerHTML = `<div class="page">${pageHead('Reports &amp; Analytics', 'Live figures from your records.')}
  <div class="grid-2" style="margin-bottom:16px"><div class="card"><div class="card-head"><h3>Monthly Admissions</h3></div><div class="card-body"><div class="chart-wrap"><canvas id="rA"></canvas></div></div></div>
  <div class="card"><div class="card-head"><h3>Monthly Fee Collection</h3></div><div class="card-body"><div class="chart-wrap"><canvas id="rF"></canvas></div></div></div></div>
  <div class="grid-3"><div class="card"><div class="card-head"><h3>Enquiry Sources</h3></div><div class="card-body"><div class="chart-wrap" style="height:220px"><canvas id="rS"></canvas></div></div></div>
  <div class="card"><div class="card-head"><h3>Course Popularity</h3></div><div class="card-body"><div class="chart-wrap" style="height:220px"><canvas id="rC"></canvas></div></div></div>
  <div class="card"><div class="card-head"><h3>Attendance Distribution</h3></div><div class="card-body"><div class="chart-wrap" style="height:220px"><canvas id="rAtt"></canvas></div></div></div></div>
  <div class="card" style="margin-top:16px"><div class="card-head"><h3>Report Library (opens in Frappe Desk)</h3></div><div class="card-body"><div class="grid-3">${REP.map(r => `<a class="btn btn-ghost" style="justify-content:flex-start" target="_blank" rel="noopener" href="/app/query-report/${encodeURIComponent(r)}">${I.report} ${r}</a>`).join('')}</div></div></div></div>`;
  setTimeout(() => {
    makeChart('rA', { type: 'line', data: { labels: st.months, datasets: [{ label: 'Admissions', data: st.monthlyAdmissions, borderColor: CBLUE, backgroundColor: 'rgba(37,99,235,.1)', fill: true, tension: .4 }] }, options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, grid: { color: gridColor() } }, x: { grid: { display: false } } } } });
    makeChart('rF', { type: 'bar', data: { labels: st.months, datasets: [{ label: 'Collected', data: st.monthlyCollection, backgroundColor: CGREEN, borderRadius: 5 }] }, options: { plugins: { legend: { display: false } }, scales: { y: { grid: { color: gridColor() } }, x: { grid: { display: false } } } } });
    const bySrc = {}; DB.enquiries.filter(inBranch).forEach(e => bySrc[e.source] = (bySrc[e.source] || 0) + 1);
    makeChart('rS', { type: 'doughnut', data: { labels: Object.keys(bySrc), datasets: [{ data: Object.values(bySrc), backgroundColor: [CBLUE, CTEAL, CNAVY, CAMBER, CGREEN, '#60a5fa', '#94a3b8', '#f59e0b', '#14b8a6'] }] }, options: { cutout: '58%', plugins: { legend: { position: 'bottom', labels: { boxWidth: 9, font: { size: 10 } } } } } });
    const byC = {}; a.S.forEach(s => { const k = s.courseName.split(' ').slice(0, 2).join(' '); byC[k] = (byC[k] || 0) + 1; }); const topc = Object.entries(byC).sort((x, y) => y[1] - x[1]).slice(0, 6);
    makeChart('rC', { type: 'bar', data: { labels: topc.map(c => c[0]), datasets: [{ data: topc.map(c => c[1]), backgroundColor: CBLUE, borderRadius: 5 }] }, options: { indexAxis: 'y', plugins: { legend: { display: false } }, scales: { x: { grid: { color: gridColor() } }, y: { grid: { display: false } } } } });
    const thr = DB.settings.attendanceThreshold || 75, b = [0, 0, 0, 0]; a.S.forEach(s => { if (s.attendance >= 90) b[0]++; else if (s.attendance >= 80) b[1]++; else if (s.attendance >= thr) b[2]++; else b[3]++; });
    makeChart('rAtt', { type: 'bar', data: { labels: ['90%+', '80-90%', thr + '-80%', '<' + thr + '%'], datasets: [{ data: b, backgroundColor: [CGREEN, CBLUE, CAMBER, CRED], borderRadius: 5 }] }, options: { plugins: { legend: { display: false } }, scales: { y: { grid: { color: gridColor() } }, x: { grid: { display: false } } } } });
  }, 30);
}
function viewStudentPortal(v) {
  clearCharts(); const s = DB.students[0];
  if (!s) { v.innerHTML = `<div class="page">${pageHead('My Portal', '')}<div class="empty">No student record is linked to your login yet. Please contact the institute office.</div></div>`; return; }
  const bal = s.totalFee - s.paid, txns = DB.feeTxns.filter(f => f.student === s.id), isParent = ME.role === 'Parent', b = DB.batches.find(x => x.id === s.batch);
  const avg = s.marks.length ? Math.round(s.marks.reduce((a, m) => a + m.obtained / m.max * 100, 0) / s.marks.length) : null;
  const mats = DB.materials.filter(m => m.course === s.course), certs = DB.certificates.filter(c => c.student === s.id);
  v.innerHTML = `<div class="page">${pageHead(isParent ? 'Parent Portal' : 'Student Portal', (isParent ? 'Viewing ' : 'Welcome back, ') + s.name.split(' ')[0] + ' — ' + s.courseName)}
  <div class="card" style="margin-bottom:16px;background:linear-gradient(120deg,var(--navy),var(--blue));color:#fff;border:none"><div class="card-body" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap">
    <div style="flex:1;min-width:180px"><div style="font-size:20px;font-weight:700">${s.name}</div><div style="opacity:.85">${s.id} · ${s.batchName}</div></div>
    <div style="display:flex;gap:24px;flex-wrap:wrap"><div><div style="opacity:.8;font-size:12px">Attendance</div><div style="font-size:24px;font-weight:800">${s.attendance}%</div></div><div><div style="opacity:.8;font-size:12px">Fee Balance</div><div style="font-size:24px;font-weight:800">${fmtINR(bal)}</div></div><div><div style="opacity:.8;font-size:12px">Avg Score</div><div style="font-size:24px;font-weight:800">${avg != null ? avg + '%' : '—'}</div></div></div></div></div>
  <div class="grid-2"><div class="card"><div class="card-head"><h3>My Batch</h3></div><div class="card-body" style="font-size:13px">${b ? `<div><b>${b.name}</b></div><div style="color:var(--text2);margin-top:4px">${b.schedule} · ${b.classroom || ''} · Trainer: ${b.trainer || '—'}</div>` : '—'}</div></div>
  <div class="card"><div class="card-head"><h3>My Results</h3></div>${s.marks.length ? `<div class="tbl-wrap"><table><thead><tr><th>Exam</th><th>Score</th><th>Grade</th></tr></thead><tbody>${s.marks.map(m => `<tr><td>${m.exam}</td><td><b>${m.obtained}/${m.max}</b></td><td>${m.grade}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty" style="padding:20px">No published results yet</div>'}</div>
  <div class="card"><div class="card-head"><h3>Fees &amp; Receipts</h3></div>${txns.length ? `<div class="tbl-wrap"><table><thead><tr><th>Receipt</th><th>Amount</th><th>Date</th></tr></thead><tbody>${txns.map(f => `<tr><td><b>${f.id}</b></td><td>${fmtINR(f.amount)}</td><td>${fmtDate(f.date)}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty" style="padding:20px">No payments yet</div>'}</div>
  <div class="card"><div class="card-head"><h3>Study Materials &amp; Certificates</h3></div><div class="mini-list">${mats.map(m => `<div class="mini-row"><div style="flex:1"><div class="mt">${m.file || m.url ? `<a class="linklike" href="${m.file || m.url}" target="_blank" rel="noopener">${m.title}</a>` : m.title}</div><div class="ms">${m.type}</div></div></div>`).join('')}${certs.map(c => `<div class="mini-row"><div style="flex:1"><div class="mt">${c.type} — ${c.id}</div><div class="ms">${fmtDate(c.issued)}</div></div></div>`).join('') || (mats.length ? '' : '<div class="empty" style="padding:20px">Nothing yet</div>')}</div></div></div></div>`;
}
/* real weekly timetable from batch schedule data */
function renderTimetable() {
  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], on = { 'Mon-Fri': [0, 1, 2, 3, 4], 'Mon-Sat': [0, 1, 2, 3, 4, 5], 'Weekend': [5, 6] };
  const B = DB.batches.filter(inBranch).filter(b => b.status === 'Running' && b.startTime);
  const slots = [...new Set(B.map(b => b.startTime))].sort();
  $('#batchBody').innerHTML = `<div class="card"><div class="card-head"><h3>Weekly Timetable</h3><span class="badge b-blue">Running batches</span></div>${slots.length ? `<div class="tbl-wrap"><table><thead><tr><th>Time</th>${days.map(d => `<th>${d.slice(0, 3)}</th>`).join('')}</tr></thead><tbody>${slots.map(sl => `<tr><td style="font-weight:700">${sl}</td>${days.map((d, di) => { const hit = B.filter(b => b.startTime === sl && (on[b.days] || []).includes(di)); return `<td style="padding:6px">${hit.map(b => `<div style="background:var(--blue-soft);border-left:3px solid var(--blue);border-radius:7px;padding:6px 8px;margin-bottom:4px"><div style="font-weight:700;font-size:12px">${b.name}</div><div style="font-size:11px;color:var(--text2)">${b.trainer || ''} · ${b.classroom || ''}</div></div>`).join('')}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>` : '<div class="empty">No running batches with a schedule</div>'}</div>
  <div class="card" style="margin-top:14px;background:var(--blue-soft);border-color:var(--blue)"><div class="card-body" style="padding:12px;font-size:12.5px;color:var(--blue)">Trainer and classroom double-booking is rejected by the server when a batch is saved.</div></div>`;
}
/* global search: tolerate empty fields */
const _openSearch0 = openSearch; openSearch = function () { try { _openSearch0(); } catch (e) { } };

/* ---------------- navigation: browser Back / Forward, deep links, in-app Back button ---------------- */
const _navBase = go;
let _navDepth = 0;
function _navUrl(r, p) { return '/institute-erp#/' + r + (p && p.id ? '/' + encodeURIComponent(p.id) : ''); }
function _navParse() {
  const m = (location.hash || '').match(/^#\/([A-Za-z]+)(?:\/(.+))?$/);
  if (!m) return null;
  const r = m[1], id = m[2] ? decodeURIComponent(m[2]) : null;
  if (r === 'studentDetail') return id ? { route: r, params: { id } } : null;
  const n = NAV.find(x => x.k === r);
  return n && canSee(n) ? { route: r, params: {} } : null;
}
go = function (r, p, opts) {
  const before = STATE.route + '|' + JSON.stringify(STATE.params || {});
  _navBase(r, p);
  if (STATE.route !== r) return;
  if (opts && opts.noPush) return;
  if (before === STATE.route + '|' + JSON.stringify(STATE.params || {})) return;
  _navDepth++;
  history.pushState({ inst: 1, route: r, params: p || {}, depth: _navDepth }, '', _navUrl(r, p));
  renderTopbar();
};
function goBack() {
  if (_navDepth > 0) history.back();
  else go(['Student', 'Parent'].includes(ME.role) ? 'myportal' : 'dashboard');
}
window.addEventListener('popstate', (e) => {
  try { closeModal(); } catch (x) { }
  let t = e.state && e.state.inst ? { route: e.state.route, params: e.state.params || {} } : _navParse();
  _navDepth = e.state && e.state.inst ? (e.state.depth || 0) : 0;
  if (!t) t = { route: ['Student', 'Parent'].includes(ME.role) ? 'myportal' : 'dashboard', params: {} };
  go(t.route, t.params, { noPush: true });
  renderTopbar();
});
/* visible Back button in the top bar on every page except the first one */
const _renderTopbar0 = renderTopbar;
renderTopbar = function () {
  _renderTopbar0();
  const tb = $('#topbar'); if (!tb || tb.querySelector('.nav-back')) return;
  const home = ['Student', 'Parent'].includes(ME.role) ? 'myportal' : 'dashboard';
  if (STATE.route === home && _navDepth === 0) return;
  const b = document.createElement('button');
  b.className = 'icon-btn nav-back'; b.title = 'Back'; b.setAttribute('aria-label', 'Back');
  b.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>';
  b.onclick = goBack;
  const hb = tb.querySelector('#hamburger');
  tb.insertBefore(b, hb ? hb.nextSibling : tb.firstChild);
};

boot();
