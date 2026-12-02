"""Attachments on wedding records must be private (plan 2.6, Attachments)."""

import frappe
from frappe import _

DOCTYPES = ("Wedding", "Wedding Event", "Wedding Cost Item", "Wedding Payment", "Wedding Need")


def refuse_public(doc, method=None):
	if doc.attached_to_doctype in DOCTYPES and not doc.is_private:
		frappe.throw(_("Files on wedding records must be private. Tick Private and upload again."))
