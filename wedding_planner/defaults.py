"""The default wedding (plan decision P17) and its global default `wedding`."""

import frappe

DEFAULT_KEY = "wedding"


def get_default_wedding_name() -> str | None:
	"""P17: (1) the ticked Planning wedding, (2) the only Planning wedding, (3) the newest
	Planning wedding, (4) the newest wedding that is not Archived, (5) none."""
	ticked = frappe.get_all(
		"Wedding",
		filters={"status": "Planning", "is_default": 1},
		fields=["name"],
		order_by="creation desc",
		limit=1,
	)
	if ticked:
		return ticked[0].name
	planning = frappe.get_all(
		"Wedding", filters={"status": "Planning"}, fields=["name"], order_by="creation desc", limit=1
	)
	if planning:
		return planning[0].name
	live = frappe.get_all(
		"Wedding", filters={"status": ["!=", "Archived"]}, fields=["name"], order_by="creation desc", limit=1
	)
	return live[0].name if live else None


def sync_default_wedding() -> str | None:
	"""Store the P17 result in the global default `wedding` (or clear it) so new forms
	and quick-entry dialogs pre-fill natively."""
	name = get_default_wedding_name()
	if name:
		frappe.defaults.set_global_default(DEFAULT_KEY, name)
	else:
		clear_default_wedding()
	return name


def clear_default_wedding() -> None:
	frappe.defaults.clear_default(DEFAULT_KEY, parent="__default")
