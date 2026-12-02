# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from wedding_planner import defaults, money, rules

MAX_BUDGET_ROWS = 50
CHILD_DOCTYPES = ("Wedding Cost Item", "Wedding Need", "Wedding Payment", "Wedding Event")


class Wedding(Document):
	def before_insert(self):
		if not self.currency:
			self.currency = frappe.db.get_default("currency") or None
		if not self.category_budgets:
			cats = frappe.get_all(
				"Wedding Category",
				filters={"is_active": 1},
				fields=["name", "default_percent"],
				order_by="creation asc",
				limit_page_length=0,
			)
			for category, amount in money.split_budget(
				flt(self.total_budget), [(c.name, c.default_percent) for c in cats]
			):
				self.append("category_budgets", {"category": category, "allocated": amount})

	def validate(self):
		rules.cap_money(self, "total_budget")
		rules.cap_text(self, "notes")
		rows = self.category_budgets or []
		if len(rows) > MAX_BUDGET_ROWS:
			frappe.throw(_("A wedding can have at most {0} category rows.").format(MAX_BUDGET_ROWS))
		seen = set()
		for r in rows:
			if r.category in seen:
				frappe.throw(_("Category {0} appears more than once.").format(r.category))
			seen.add(r.category)
			rules.cap_money(r, "allocated")
		self.allocated_total = flt(sum(flt(r.allocated) for r in rows), 2)
		self.unallocated = flt(flt(self.total_budget) - self.allocated_total, 2)
		if self.allocated_total > flt(self.total_budget):
			frappe.msgprint(
				_("The category amounts add up to more than the total budget."),
				indicator="orange",
				alert=True,
			)
		if self.status != "Planning":
			self.is_default = 0

	def on_update(self):
		if self.is_default:
			others = frappe.get_all(
				"Wedding", filters={"is_default": 1, "name": ["!=", self.name]}, pluck="name"
			)
			for other in others:
				frappe.db.set_value("Wedding", other, "is_default", 0, update_modified=False)
		defaults.sync_default_wedding()

	def on_trash(self):
		for dt in CHILD_DOCTYPES:
			if frappe.get_all(dt, filters={"wedding": self.name}, limit=1):
				frappe.throw(
					_(
						"This wedding has cost items, needs, payments or events. "
						"Set the status to Archived instead."
					)
				)

	def after_delete(self):
		defaults.sync_default_wedding()

	def after_rename(self, old, new, merge=False):
		defaults.sync_default_wedding()

	def onload(self):
		from wedding_planner.api import totals_for

		self.set_onload("totals", totals_for(self.name))
