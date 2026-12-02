"""Small shared checks for the controllers (plan 2.1 caps, rule T5, currency)."""

import frappe
from frappe import _
from frappe.utils import cstr, flt

from wedding_planner import defaults

MAX_MONEY = 1e10
MAX_NOTE = 2000
ADMIN_ROLES = ("Wedding Admin", "System Manager")


def is_admin() -> bool:
	return bool(set(ADMIN_ROLES) & set(frappe.get_roles()))


def cap_money(doc, *fields) -> None:
	for f in fields:
		if flt(doc.get(f)) > MAX_MONEY:
			frappe.throw(_("{0} is too large.").format(_(doc.meta.get_label(f))))


def cap_text(doc, *fields) -> None:
	for f in fields:
		if len(cstr(doc.get(f))) > MAX_NOTE:
			frappe.throw(
				_("{0} can have at most {1} characters.").format(_(doc.meta.get_label(f)), MAX_NOTE)
			)


def fill_wedding(doc) -> None:
	"""Rule T5: a record saved without a wedding gets the default wedding."""
	if doc.get("wedding"):
		return
	name = defaults.get_default_wedding_name()
	if not name:
		frappe.throw(_("Create a wedding first."))
	doc.wedding = name


def wedding_currency(wedding: str | None) -> str | None:
	return frappe.db.get_value("Wedding", wedding, "currency") if wedding else None
