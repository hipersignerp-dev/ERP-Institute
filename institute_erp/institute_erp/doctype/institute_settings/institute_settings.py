import frappe
from frappe import _
from frappe.model.document import Document


class InstituteSettings(Document):
    def validate(self):
        import json
        try:
            scale = json.loads(self.grade_scale or "[]")
            assert scale and all(len(x) == 2 for x in scale)
        except Exception:
            frappe.throw(_("Grade Scale must be JSON like [[90,\"A+\"],[0,\"F\"]]"))
