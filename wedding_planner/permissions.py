"""Permission helpers that are not DocType rules."""

import frappe

APP_ROLES = ("Wedding Member", "Wedding Admin", "System Manager")


def has_app_permission() -> bool:
	"""Show the app on the apps screen for the three roles of the app."""
	return bool(set(APP_ROLES) & set(frappe.get_roles()))
