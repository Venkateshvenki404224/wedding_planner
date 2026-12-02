# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, now_datetime

from wedding_planner import money, rules

OPEN_FIELDS = ("item_name", "category", "quantity", "expected_each", "needed_by")
DECISIONS = ("Approved", "Rejected")


def _changed(old, new) -> bool:
	"""Numbers compare as numbers: the form sends 150, the database holds 150.0."""
	if f_is_num(old) or f_is_num(new):
		return flt(old) != flt(new)
	return cstr(old) != cstr(new)


def f_is_num(v) -> bool:
	return isinstance(v, (int, float)) and not isinstance(v, bool)


class WeddingNeed(Document):
	def before_validate(self):
		rules.fill_wedding(self)

	def validate(self):
		rules.cap_money(self, "expected_each")
		rules.cap_text(self, "notes", "decision_reason")
		if self.quantity is not None and not 0 < flt(self.quantity) <= 1e6:
			frappe.throw(_("Quantity must be more than 0 and at most 1,000,000."))
		self.expected_total = money.need_expected_total(self.quantity, self.expected_each)
		rules.cap_money(self, "expected_total")
		self.currency = rules.wedding_currency(self.wedding)
		admin = rules.is_admin()
		before = self.get_doc_before_save()
		if not before:
			if not admin and self.status != "Requested":
				frappe.throw(_("A new need must start as Requested."))
			if self.status in DECISIONS:
				self._decide()
			return
		if before.status != self.status:
			self._check_status_change(before.status, admin)
		if not admin and before.status != "Requested":
			for f in OPEN_FIELDS:
				if _changed(before.get(f), self.get(f)):
					frappe.throw(
						_("This need has been decided. You can only change its status and notes now.")
					)

	def _check_status_change(self, old, new_admin):
		new = self.status
		admin = new_admin
		if old == "Requested" and new in DECISIONS:
			if not admin:
				frappe.throw(_("Only a Wedding Admin can approve or reject a need."))
			self._decide()
		elif old == "Approved" and new == "Bought":
			if not (admin or self.owner == frappe.session.user):
				frappe.throw(_("Only the person who asked, or an admin, can mark this need as Bought."))
		elif not admin:
			frappe.throw(_("Only a Wedding Admin can change the status like this."))
		elif new in DECISIONS:
			self._decide()
		if new == "Requested":
			self.decided_by = None
			self.decided_by_name = None
			self.decided_on = None

	def _decide(self):
		self.decided_by = frappe.session.user
		self.decided_by_name = frappe.utils.get_fullname(frappe.session.user)
		self.decided_on = now_datetime()

	def on_trash(self):
		if rules.is_admin():
			return
		if self.cost_item:
			frappe.throw(_("Only an admin can delete a need that has a cost item."))
		if self.owner != frappe.session.user or self.status != "Requested":
			frappe.throw(_("You can only delete your own need while it is Requested."))
