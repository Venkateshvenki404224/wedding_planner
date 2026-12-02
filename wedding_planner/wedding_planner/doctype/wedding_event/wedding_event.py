# Copyright (c) 2026, Benchpress and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from wedding_planner import rules


class WeddingEvent(Document):
	def before_validate(self):
		rules.fill_wedding(self)

	def validate(self):
		rules.cap_text(self, "venue_note")
