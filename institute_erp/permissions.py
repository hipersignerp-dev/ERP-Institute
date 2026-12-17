"""Row-level rules: Student / Parent portal users can only see their own records.
Staff roles are unaffected (their scope is controlled by Role Permissions + Branch/Company User Permissions)."""
import frappe

PORTAL_ROLES = {"Institute Student", "Institute Parent"}
STAFF_ROLES = {"System Manager", "Institute Admin", "Institute Director", "Institute Principal", "Admission Counsellor",
               "Institute Accountant", "Institute Trainer", "Institute HR Manager", "Placement Officer"}


def is_portal_only(user):
    roles = set(frappe.get_roles(user))
    return bool(roles & PORTAL_ROLES) and not (roles & STAFF_ROLES) and user != "Administrator"


def own_students(user):
    return frappe.get_all("Institute Student", or_filters={"user": user, "guardian_user": user}, pluck="name")


def student_conditions(user=None):
    user = user or frappe.session.user
    if not is_portal_only(user):
        return ""
    return f"(`tabInstitute Student`.user = {frappe.db.escape(user)} or `tabInstitute Student`.guardian_user = {frappe.db.escape(user)})"


def _student_in(doctype, user):
    user = user or frappe.session.user
    if not is_portal_only(user):
        return ""
    names = own_students(user)
    if not names:
        return "1=0"
    ins = ",".join(frappe.db.escape(n) for n in names)
    return f"`tab{doctype}`.student in ({ins})"


def fee_payment_conditions(user=None):
    return _student_in("Institute Fee Payment", user)


def certificate_conditions(user=None):
    return _student_in("Institute Certificate", user)


def refund_conditions(user=None):
    return _student_in("Institute Refund", user)


def material_conditions(user=None):
    user = user or frappe.session.user
    if not is_portal_only(user):
        return ""
    courses = frappe.get_all("Institute Student", or_filters={"user": user, "guardian_user": user}, pluck="course")
    if not courses:
        return "1=0"
    ins = ",".join(frappe.db.escape(c) for c in courses)
    return f"`tabInstitute Learning Material`.course in ({ins})"


def has_student_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if not is_portal_only(user):
        return True
    if permission_type not in (None, "read"):
        return False
    return user in (doc.user, doc.guardian_user)


def has_student_link_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if not is_portal_only(user):
        return True
    if permission_type not in (None, "read"):
        return False
    return doc.student in own_students(user)
