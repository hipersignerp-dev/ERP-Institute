/* Institute ERP: apply the premium sign-in look on /login. Cosmetic only: Frappe's own login form, 2FA and sessions are untouched. */
(function () {
  if (location.pathname.replace(/\/+$/, "") !== "/login") return;
  var css = document.createElement("link");
  css.rel = "stylesheet"; css.href = "/assets/institute_erp/css/login.css";
  document.head.appendChild(css);
  function apply() {
    if (document.querySelector(".inst-shell")) return;
    document.body.classList.add("inst-login");
    var d = document.createElement("div");
    d.className = "inst-shell";
    d.innerHTML =
      '<div class="inst-hero"><div>' +
      '<div class="inst-brand"><i><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l14 8-14 8z"/></svg></i><span>Hipersign</span></div>' +
      '<h1>Run your entire institute<br>from one platform.</h1>' +
      '<p>Admissions, students, batches, fees, attendance, examinations, placements and certification \u2014 connected end to end, in a single premium workspace.</p>' +
      '<div style="margin-top:30px">' +
      '<div class="inst-feat"><b>\u2713</b> Enquiry to admission to alumni lifecycle</div>' +
      '<div class="inst-feat"><b>\u2713</b> Real-time fee collection &amp; accounting</div>' +
      '<div class="inst-feat"><b>\u2713</b> Multi-branch &amp; multi-institute ready</div>' +
      '</div></div><div class="inst-foot">Hipersign Institute ERP</div></div><div class="inst-side"></div>';
    document.body.insertBefore(d, document.body.firstChild);
    var h = document.querySelector(".page-card-head h4, main h4");
    if (h) h.textContent = "Sign in to continue";
    var t = document.querySelector(".page-card-head") || (h && h.parentNode);
    if (t && !t.querySelector(".inst-sub")) { var s = document.createElement("div"); s.className = "inst-sub"; s.textContent = "Use your institute account to open the workspace"; t.appendChild(s); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", apply); else apply();
  /* Frappe re-renders the heading when switching login / forgot-password views */
  document.addEventListener("click", function () { setTimeout(function () { var h = document.querySelector(".page-card-head h4, main h4"); if (h && /^(Login to|Sign In$)/i.test(h.textContent)) h.textContent = "Sign in to continue"; }, 50); });
})();
