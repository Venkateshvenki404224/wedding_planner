# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class WeddingCategory(Document):
	def validate(self):
		if not 0 <= flt(self.default_percent) <= 100:
			frappe.throw(_("Default percent must be between 0 and 100."))

	def on_trash(self):
		used = (
			frappe.get_all("Wedding Cost Item", filters={"category": self.name}, limit=1)
			or frappe.get_all("Wedding Need", filters={"category": self.name}, limit=1)
			or frappe.get_all(
				"Wedding Category Budget", filters={"category": self.name}, fields=["name"], limit=1
			)
		)
		if used:
			frappe.throw(_("This category is in use. Untick Active instead."))
