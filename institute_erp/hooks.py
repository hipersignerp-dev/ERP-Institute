app_name = "institute_erp"
app_title = "Institute ERP"
app_publisher = "Hipersign"
app_description = "Hipersign Institute ERP"
app_email = "hipersignerp@gmail.com"
app_license = "mit"
required_apps = ["erpnext"]

after_install = "institute_erp.setup.install.after_install"
after_migrate = "institute_erp.setup.install.after_migrate"

# Student / Parent portal users only ever see their own records (enforced server side)
permission_query_conditions = {
    "Institute Student": "institute_erp.permissions.student_conditions",
    "Institute Fee Payment": "institute_erp.permissions.fee_payment_conditions",
    "Institute Certificate": "institute_erp.permissions.certificate_conditions",
    "Institute Refund": "institute_erp.permissions.refund_conditions",
    "Institute Learning Material": "institute_erp.permissions.material_conditions",
}
has_permission = {
    "Institute Student": "institute_erp.permissions.has_student_permission",
    "Institute Fee Payment": "institute_erp.permissions.has_student_link_permission",
    "Institute Certificate": "institute_erp.permissions.has_student_link_permission",
}

scheduler_events = {
    "daily": [
        "institute_erp.tasks.update_batch_status",
        "institute_erp.tasks.followup_reminders",
        "institute_erp.tasks.overdue_fee_alerts",
        "institute_erp.tasks.low_attendance_alerts",
    ],
}

# Full-screen workspace page lives at /institute-erp (see www/). Desk shortcut is on the workspace.
website_route_rules = [{"from_route": "/institute-erp/<path:app_path>", "to_route": "institute-erp"}]
fixtures = []


# Tile on the Frappe apps screen (/desk). Opens the full-screen workspace in the SAME tab.
add_to_apps_screen = [
    {
        "name": "institute_erp",
        "logo": "/assets/institute_erp/images/institute-erp.svg",
        "title": "Institute ERP",
        "route": "/institute-erp",
    }
]


# ---- keep users inside the Institute workspace (no standard ERPNext screens) ----
app_include_js = "/assets/institute_erp/js/desk_redirect.js"
web_include_js = "/assets/institute_erp/js/login.js"

# Desk routes of the Institute workspace forward (server side, no flash) to the full-screen workspace
website_redirects = [
    {"source": r"(desk|app)/institute-erp(-home)?", "target": "/institute-erp"},
]

# Institute roles land in the workspace after sign-in
role_home_page = {
    "Institute Admin": "institute-erp",
    "Institute Director": "institute-erp",
    "Institute Principal": "institute-erp",
    "Admission Counsellor": "institute-erp",
    "Institute Accountant": "institute-erp",
    "Institute Trainer": "institute-erp",
    "Institute HR Manager": "institute-erp",
    "Placement Officer": "institute-erp",
    "Institute Student": "institute-erp",
    "Institute Parent": "institute-erp",
}
