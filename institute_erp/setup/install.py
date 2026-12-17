import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = ["Institute Admin", "Institute Director", "Institute Principal", "Admission Counsellor", "Institute Accountant",
         "Institute Trainer", "Institute HR Manager", "Placement Officer", "Institute Student", "Institute Parent"]

INTEGRATIONS = [
    ("WhatsApp Business", "Messaging", "Send automated messages & templates"),
    ("Meta Lead Ads", "Messaging", "Capture leads from FB/Instagram ads"),
    ("Razorpay", "Payments", "Online fee payment gateway"),
    ("Cashfree", "Payments", "Payment collection & payouts"),
    ("UPI", "Payments", "Direct UPI collections"),
    ("Google Workspace", "Calendar & Meetings", "Calendar, Drive & email sync"),
    ("Zoom", "Calendar & Meetings", "Online live classes"),
    ("Google Meet", "Calendar & Meetings", "Video classes integration"),
    ("Moodle", "Learning", "External LMS sync"),
    ("SMS Gateway", "Messaging", "Bulk transactional SMS"),
    ("Biometric Devices", "Devices", "Staff & student attendance"),
    ("Tally / ERPNext", "Accounting", "Accounting sync"),
]

CUSTOM_FIELDS = {
    "Employee": [
        {"fieldname": "institute_section", "label": "Institute", "fieldtype": "Section Break", "insert_after": "company"},
        {"fieldname": "is_trainer", "label": "Is Trainer", "fieldtype": "Check", "insert_after": "institute_section"},
        {"fieldname": "institute_branch", "label": "Institute Branch", "fieldtype": "Link", "options": "Institute Branch",
         "insert_after": "is_trainer", "search_index": 1},
        {"fieldname": "monthly_salary", "label": "Monthly Salary", "fieldtype": "Currency", "insert_after": "institute_branch"},
    ]
}


EMPLOYEE_PERMS = {  # staff are ERPNext Employees; give institute roles the access they need
    "Institute Admin": ("read", "write", "create"), "Institute HR Manager": ("read", "write", "create"),
    "Institute Director": ("read",), "Institute Principal": ("read",), "Institute Trainer": ("read",),
}


def after_install():
    ensure()


def after_migrate():
    ensure()


def ensure():
    for r in ROLES:
        if not frappe.db.exists("Role", r):
            frappe.get_doc({"doctype": "Role", "role_name": r, "desk_access": 0 if r in ("Institute Student", "Institute Parent") else 1}).insert(ignore_permissions=True)
    create_custom_fields(CUSTOM_FIELDS, update=True)
    from frappe.permissions import add_permission, update_permission_property
    for role, ptypes in EMPLOYEE_PERMS.items():
        add_permission("Employee", role, 0)
        for pt in ptypes:
            update_permission_property("Employee", role, 0, pt, 1)
    for n, cat, d in INTEGRATIONS:
        if not frappe.db.exists("Institute Integration", n):
            frappe.get_doc({"doctype": "Institute Integration", "integration_name": n, "category": cat,
                            "description": d, "status": "Not Configured"}).insert(ignore_permissions=True)
    frappe.db.commit()
