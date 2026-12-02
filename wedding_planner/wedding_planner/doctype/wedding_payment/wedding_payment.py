# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, fmt_money, getdate, today

from wedding_planner import payments, rules

PRIVATE_PREFIX = "/private/files/"


class WeddingPayment(Document):
	def validate(self):
		rules.cap_money(self, "amount")
		rules.cap_text(self, "note")
		if self.amount is not None and flt(self.amount) <= 0:
			frappe.throw(_("The amount must be more than zero."))
		if self.payment_date and getdate(self.payment_date) > getdate(today()):
			frappe.throw(_("The payment date cannot be in the future."))
		if self.receipt and not cstr(self.receipt).startswith(PRIVATE_PREFIX):
			frappe.throw(_("Upload the receipt as a private file."))

		item = (
			frappe.db.get_value(
				"Wedding Cost Item",
				self.cost_item,
				["wedding", "status", "agreed_amount", "currency"],
				as_dict=True,
			)
			if self.cost_item
			else None
		)
		if item:
			if self.is_new() and item.status == "Cancelled":
				frappe.throw(_("This item is Cancelled. You cannot add a payment to it."))
			self.wedding = item.wedding
			self.currency = item.currency
		self._set_payer()
		if item and flt(item.agreed_amount) > 0:
			self._warn_overpaid(flt(item.agreed_amount), item.currency)

	def _set_payer(self):
		name = cstr(self.paid_by_name).strip()
		if name:
			self.paid_by_name = name
			self.paid_by_user = None
			self.payer = name
		elif self.paid_by_user:
			self.payer = frappe.utils.get_fullname(self.paid_by_user)
		else:
			frappe.throw(_("Say who paid: pick a member or type a name."))

	def _warn_overpaid(self, agreed, currency):
		others = frappe.get_all(
			"Wedding Payment",
			filters={"cost_item": self.cost_item, "name": ["!=", self.name or ""]},
			fields=["amount"],
			limit_page_length=0,
		)
		total = flt(self.amount) + sum(flt(o.amount) for o in others)
		if total > agreed:
			frappe.msgprint(
				_("Payments of {0} are more than the agreed amount of {1}.").format(
					fmt_money(total, currency=currency), fmt_money(agreed, currency=currency)
				),
				indicator="orange",
				alert=True,
			)

	def on_update(self):
		payments.recompute_item(self.cost_item)

	def after_delete(self):
		payments.recompute_item(self.cost_item)
