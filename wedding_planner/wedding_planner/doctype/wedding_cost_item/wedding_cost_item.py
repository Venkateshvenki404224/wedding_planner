# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from wedding_planner import money, payments, rules


class WeddingCostItem(Document):
	def before_validate(self):
		rules.fill_wedding(self)

	def validate(self):
		before = self.get_doc_before_save()
		rules.cap_money(self, "estimate", "agreed_amount")
		rules.cap_text(self, "notes")
		wedding_status = frappe.db.get_value("Wedding", self.wedding, "status")
		if self.is_new() and wedding_status == "Archived":
			frappe.throw(_("This wedding is archived. Pick another wedding."))
		self._check_category(before)
		self._check_event()

		paid = 0.0 if self.is_new() else payments.sum_payments(self.name)
		agreed = flt(self.agreed_amount)
		self._apply_status(before, agreed, paid)

		self.paid_amount = paid
		self.expected_cost = money.item_expected_cost(flt(self.estimate), agreed)
		self.balance = money.item_balance(agreed, paid, self.status)
		self.payment_state = money.item_payment_state(agreed, paid)
		self.currency = rules.wedding_currency(self.wedding)

		if before and before.status != "Cancelled" and self.status == "Cancelled" and paid > 0:
			frappe.msgprint(
				_(
					"This item has payments of {0}. They will no longer count in Paid. "
					"If the money was not returned, keep the item and set the agreed amount to what was paid."
				).format(fmt_money(paid, currency=self.currency)),
				indicator="orange",
			)
		self._warn_category_over_budget()

	def _check_category(self, before):
		if not self.category or (before and before.category == self.category):
			return
		if not frappe.db.get_value("Wedding Category", self.category, "is_active"):
			frappe.throw(_("Category {0} is not active.").format(self.category))

	def _check_event(self):
		if self.event and frappe.db.get_value("Wedding Event", self.event, "wedding") != self.wedding:
			frappe.throw(_("The event belongs to another wedding."))

	def _apply_status(self, before, agreed, paid):
		fully_paid = agreed > 0 and paid >= agreed
		if self.status == "Paid" and not fully_paid:
			if before and before.status == "Paid":
				self.status = "Booked"
			else:
				frappe.throw(_("Paid is set automatically when the payments cover the agreed amount."))
		self.status = money.item_auto_status(self.status, agreed, paid)
		if self.status == "Booked" and agreed <= 0:
			frappe.throw(_("Enter the agreed amount before setting the status to Booked."))

	def _warn_category_over_budget(self):
		if self.status == "Cancelled" or not self.category:
			return
		allocated = flt(
			sum(
				flt(r.allocated)
				for r in frappe.get_all(
					"Wedding Category Budget",
					filters={"parent": self.wedding, "category": self.category},
					fields=["allocated"],
				)
			)
		)
		if allocated <= 0:
			return
		others = frappe.get_all(
			"Wedding Cost Item",
			filters={
				"wedding": self.wedding,
				"category": self.category,
				"status": ["!=", "Cancelled"],
				"name": ["!=", self.name or ""],
			},
			fields=["estimate", "agreed_amount"],
			limit_page_length=0,
		)
		total = flt(self.expected_cost) + sum(
			money.item_expected_cost(flt(o.estimate), flt(o.agreed_amount)) for o in others
		)
		if total > allocated:
			frappe.msgprint(
				_("{0} is now over its budget: {1} against {2}.").format(
					self.category,
					fmt_money(total, currency=self.currency),
					fmt_money(allocated, currency=self.currency),
				),
				indicator="orange",
				alert=True,
			)

	def on_trash(self):
		if frappe.get_all("Wedding Payment", filters={"cost_item": self.name}, limit=1):
			frappe.throw(_("This item has payments. Set it to Cancelled instead."))
