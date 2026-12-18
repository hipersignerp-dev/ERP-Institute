/* Institute ERP: keep users inside the Institute workspace (/institute-erp).
   - The Institute ERP desk workspace / sidebar entries always forward to the full-screen workspace.
   - Users who only hold Institute roles (no System Manager) never see the standard Desk at all. */
(function () {
  var TARGET = "/institute-erp";
  var INSTITUTE_ROLES = ["Admission Counsellor", "Placement Officer"];
  function go() { if (location.pathname.indexOf(TARGET) !== 0) window.location.replace(TARGET); }
  function roles() { return (window.frappe && frappe.boot && frappe.boot.user && frappe.boot.user.roles) || []; }
  function isInstituteOnly() {
    var r = roles();
    if (r.indexOf("System Manager") >= 0) return false;
    return r.some(function (x) { return x.indexOf("Institute ") === 0 || INSTITUTE_ROLES.indexOf(x) >= 0; });
  }
  function slug(x) { return String(x || "").toLowerCase().replace(/[\s_]+/g, "-"); }
  function check() {
    var route = []; try { route = frappe.get_route() || []; } catch (e) { }
    var first = slug(route[0]);
    if (first === "institute-erp" || first === "institute-erp-home") return go();
    if (isInstituteOnly()) go();
  }
  $(document).on("startup", function () {
    check();
    try { frappe.router.on("change", check); } catch (e) { }
  });
})();
