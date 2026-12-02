"""Install, migrate and uninstall hooks. Nothing here touches cards, charts or the workspace."""

import frappe

from wedding_planner.defaults import clear_default_wedding, sync_default_wedding

SETTINGS = "Wedding Planner Settings"

# REQ CAT-02, in this order. The percentages sum to 100 and are editable suggestions.
DEFAULT_CATEGORIES = [
	("Venue / Marriage Hall", 14),
	("Catering", 23),
	("Decoration / Mandap", 7),
	("Photography and Video", 6),
	("Jewellery", 12),
	("Clothes", 10),
	("Makeup and Mehendi", 3),
	("Pandit / Priest and Puja Items", 2),
	("Invitations", 2),
	("Music / DJ / Band", 2),
	("Transport / Baraat", 2),
	("Guest Accommodation", 2),
	("Return Gifts and Gifts for Relatives", 3),
	("Honeymoon", 5),
	("Miscellaneous / Contingency", 7),
]


def ensure_default_categories() -> None:
	"""Insert the default categories once. After the marker is set this never creates,
	renames or overwrites a category (REQ SET-04)."""
	if frappe.db.get_single_value(SETTINGS, "categories_seeded"):
		return
	for category_name, percent in DEFAULT_CATEGORIES:
		if frappe.db.exists("Wedding Category", category_name):
			continue
		frappe.get_doc(
			{
				"doctype": "Wedding Category",
				"category_name": category_name,
				"default_percent": percent,
				"is_active": 1,
			}
		).insert()
	frappe.db.set_single_value(SETTINGS, "categories_seeded", 1)


def after_install() -> None:
	ensure_default_categories()
	sync_default_wedding()


def after_sync() -> None:
	ensure_default_categories()


def after_migrate() -> None:
	ensure_default_categories()
	sync_default_wedding()


def before_uninstall() -> None:
	clear_default_wedding()
