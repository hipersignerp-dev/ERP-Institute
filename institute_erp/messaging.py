"""Outbound messaging. Only channels that are really configured are sent; nothing is faked.
 - Email: frappe.sendmail (needs an outgoing Email Account on the site)
 - SMS: Frappe's SMS Settings gateway (needs SMS Settings configured)
 - WhatsApp: provider adapter not wired yet -> log is marked 'Provider Not Configured'
 - In-app: Notification Log for the linked portal user"""
import frappe
from frappe.utils import now_datetime


def deliver(log):
    doc = frappe.get_doc("Institute Communication Log", log)
    status, resp = "Failed", ""
    try:
        if doc.channel == "Email":
            if not frappe.db.exists("Email Account", {"enable_outgoing": 1}):
                status, resp = "Provider Not Configured", "No outgoing Email Account is enabled."
            else:
                frappe.sendmail(recipients=[doc.mobile], subject="Hipersign Institute", message=doc.message, now=True)
                status = "Sent"
        elif doc.channel == "SMS":
            from frappe.core.doctype.sms_settings.sms_settings import send_sms
            if not frappe.db.get_single_value("SMS Settings", "sms_gateway_url"):
                status, resp = "Provider Not Configured", "SMS Settings has no gateway URL."
            else:
                send_sms([doc.mobile], doc.message)
                status = "Sent"
        elif doc.channel == "In-app":
            user = frappe.db.get_value("Institute Student", doc.student, "user") if doc.student else None
            if user:
                frappe.get_doc({"doctype": "Notification Log", "for_user": user, "type": "Alert",
                                "subject": doc.message[:140]}).insert(ignore_permissions=True)
                status = "Sent"
            else:
                status, resp = "Failed", "Student has no portal user."
        else:  # WhatsApp
            status, resp = "Provider Not Configured", "WhatsApp Business API adapter is not configured."
    except Exception as e:
        status, resp = "Failed", str(e)[:500]
        frappe.log_error(title="Institute message delivery failed")
    frappe.db.set_value("Institute Communication Log", log, {"status": status, "provider_response": resp,
                                                              "sent_on": now_datetime() if status == "Sent" else None})
