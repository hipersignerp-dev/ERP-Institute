import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, get_time

from institute_erp.utils import DAY_SETS


class InstituteBatch(Document):
    def validate(self):
        if self.end_date and getdate(self.end_date) < getdate(self.start_date):
            frappe.throw(_("End Date cannot be before Start Date"))
        if get_time(self.end_time) <= get_time(self.start_time):
            frappe.throw(_("End Time must be after Start Time"))
        if self.capacity and self.enrolled and int(self.capacity) < int(self.enrolled):
            frappe.throw(_("Capacity {0} is below current enrolment {1}").format(self.capacity, self.enrolled))
        self.check_conflicts()

    def check_conflicts(self):
        """Trainer and classroom cannot be double-booked in an overlapping date range / day / time slot."""
        if self.status == "Completed":
            return
        others = frappe.get_all(
            "Institute Batch",
            filters={"name": ["!=", self.name or ""], "status": ["in", ["Upcoming", "Running"]]},
            fields=["name", "trainer", "classroom", "branch", "schedule_days", "start_time", "end_time", "start_date", "end_date"],
        )
        mine_days = DAY_SETS.get(self.schedule_days, set())
        for o in others:
            same_trainer = self.trainer and o.trainer == self.trainer
            same_room = self.classroom and o.classroom == self.classroom and o.branch == self.branch
            if not (same_trainer or same_room):
                continue
            if not (mine_days & DAY_SETS.get(o.schedule_days, set())):
                continue
            if not (get_time(self.start_time) < get_time(o.end_time) and get_time(o.start_time) < get_time(self.end_time)):
                continue
            s1, e1 = getdate(self.start_date), getdate(self.end_date or "2999-12-31")
            s2, e2 = getdate(o.start_date), getdate(o.end_date or "2999-12-31")
            if s1 <= e2 and s2 <= e1:
                what = _("Trainer") if same_trainer else _("Classroom")
                frappe.throw(_("{0} is already booked by batch {1} in this slot").format(what, o.name), title=_("Timetable conflict"))

    def on_trash(self):
        if frappe.db.exists("Institute Student", {"batch": self.name}):
            frappe.throw(_("Batch has students; transfer them first."))
