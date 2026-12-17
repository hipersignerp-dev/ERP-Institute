import frappe

no_cache = 1


def get_context(context):
    """Workspace shell. Authentication is Frappe's own session; every data call is permission-checked server-side."""
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/institute-erp"
        raise frappe.Redirect
    if not frappe.db.exists("DocType", "Institute Settings"):
        frappe.throw("Institute ERP is not installed on this site.")
    context.no_cache = 1
    context.show_sidebar = False
    context.csrf_token = frappe.sessions.get_csrf_token()
    return context
