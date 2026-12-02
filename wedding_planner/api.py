"""Whitelisted methods of Wedding Planner (plan section 3.1). Nothing else is whitelisted.

Every method starts with _require_role(). Reads accept GET and POST (the number card
widget posts); writes accept POST only.
"""

import frappe
from frappe import _
from frappe.utils import add_days, today

from frappe.rate_limiter import rate_limit

from wedding_planner import defaults, money

ALL_ROLES = ("Wedding Member", "Wedding Admin", "System Manager")
ADMIN_ROLES = ("Wedding Admin", "System Manager")

BUDGET_REPORT = "Budget by Category"
OUTSTANDING_REPORT = "Outstanding Payments"

ZERO_TOTALS = {
	"wedding": None,
	"title": "",
	"currency": "",
	"wedding_date": None,
	"budget": 0,
	"allocated": 0,
	"unallocated": 0,
	"estimated": 0,
	"committed": 0,
	"paid": 0,
	"balance_to_pay": 0,
	"expected_cost": 0,
	"budget_left": 0,
	"categories_over_budget": 0,
	"due_in_14_days": 0,
	"needs_waiting": 0,
	"days_to_wedding": None,
}


def _require_role(*roles: str) -> None:
	if not set(roles) & set(frappe.get_roles()):
		frappe.throw(_("You do not have permission for this action."), frappe.PermissionError)


def _wedding_fields(name: str) -> dict | None:
	rows = frappe.get_list(
		"Wedding",
		filters={"name": name},
		fields=["name", "title", "currency", "wedding_date", "status"],
		limit=1,
	)
	return rows[0] if rows else None


# --- 1, 2: default wedding and totals ---------------------------------------


@frappe.whitelist(methods=["GET", "POST"])
def get_default_wedding():
	_require_role(*ALL_ROLES)
	name = defaults.get_default_wedding_name()
	if not name or not frappe.has_permission("Wedding", "read", doc=name):
		return None
	return _wedding_fields(name)


def totals_for(name: str) -> dict:
	"""The totals dict (plan 3.2) of one wedding. Rows come from frappe.get_list, so
	the caller's permissions apply; the arithmetic is money.wedding_totals."""
	row = frappe.get_list(
		"Wedding",
		filters={"name": name},
		fields=["name", "title", "currency", "wedding_date", "total_budget", "status"],
		limit_page_length=1,
	)
	if not row:
		return dict(ZERO_TOTALS)
	budget_rows = frappe.get_list(
		"Wedding Category Budget",
		parent_doctype="Wedding",
		filters={"parent": name, "parenttype": "Wedding"},
		fields=["category", "allocated"],
		limit_page_length=0,
	)
	items = frappe.get_list(
		"Wedding Cost Item",
		filters={"wedding": name},
		fields=[
			"category",
			"estimate",
			"agreed_amount",
			"paid_amount",
			"status",
			"balance_due_date",
		],
		limit_page_length=0,
	)
	waiting = frappe.get_list(
		"Wedding Need",
		filters={"wedding": name, "status": "Requested"},
		fields=["name"],
		limit_page_length=0,
	)
	return money.wedding_totals(row[0], budget_rows, items, len(waiting), today())


@frappe.whitelist(methods=["GET", "POST"])
def wedding_totals(wedding: str | None = None):
	_require_role(*ALL_ROLES)
	name = wedding or defaults.get_default_wedding_name()
	if not name:
		return dict(ZERO_TOTALS)
	frappe.has_permission("Wedding", "read", doc=name, throw=True)
	return totals_for(name)


# --- 3 to 12: number card methods -------------------------------------------


def _card(metric: str):
	"""One card: {value, fieldtype, route, route_options}. The money value is read
	through wedding_totals(), so every card follows the default wedding."""
	_require_role(*ALL_ROLES)
	totals = wedding_totals()
	wedding = totals["wedding"]
	fieldtype, key, target = CARDS[metric]
	value = totals.get(key)
	route, route_options = _target(target, wedding)
	return {"value": value, "fieldtype": fieldtype, "route": route, "route_options": route_options}


def _target(target: str, wedding: str | None):
	options = {"wedding": wedding} if wedding else {}
	if target == "wedding":
		return (["Form", "Wedding", wedding] if wedding else ["List", "Wedding"]), {}
	if target == "budget_report":
		return ["query-report", BUDGET_REPORT], options
	if target == "outstanding_report":
		return ["query-report", OUTSTANDING_REPORT], options
	if target == "due_items":
		return ["List", "Wedding Cost Item"], {
			**options,
			"status": "Booked",
			"balance": [">", 0],
			"balance_due_date": ["<=", add_days(today(), 14)],
		}
	if target == "needs":
		return ["List", "Wedding Need"], {**options, "status": "Requested"}
	# days_to_wedding: no card on the workspace; opens the wedding too
	return _target("wedding", wedding)


# metric -> (fieldtype, totals key, click target)
CARDS = {
	"total_budget": ("Currency", "budget", "wedding"),
	"estimated": ("Currency", "estimated", "budget_report"),
	"committed": ("Currency", "committed", "budget_report"),
	"paid": ("Currency", "paid", "budget_report"),
	"balance_to_pay": ("Currency", "balance_to_pay", "outstanding_report"),
	"budget_left": ("Currency", "budget_left", "wedding"),
	"categories_over_budget": ("Int", "categories_over_budget", "budget_report"),
	"due_14_days": ("Currency", "due_in_14_days", "due_items"),
	"needs_waiting": ("Int", "needs_waiting", "needs"),
	"days_to_wedding": ("Int", "days_to_wedding", "wedding"),
}


@frappe.whitelist(methods=["GET", "POST"])
def card_total_budget(filters=None):
	return _card("total_budget")


@frappe.whitelist(methods=["GET", "POST"])
def card_estimated(filters=None):
	return _card("estimated")


@frappe.whitelist(methods=["GET", "POST"])
def card_committed(filters=None):
	return _card("committed")


@frappe.whitelist(methods=["GET", "POST"])
def card_paid(filters=None):
	return _card("paid")


@frappe.whitelist(methods=["GET", "POST"])
def card_balance_to_pay(filters=None):
	return _card("balance_to_pay")


@frappe.whitelist(methods=["GET", "POST"])
def card_budget_left(filters=None):
	return _card("budget_left")


@frappe.whitelist(methods=["GET", "POST"])
def card_categories_over_budget(filters=None):
	return _card("categories_over_budget")


@frappe.whitelist(methods=["GET", "POST"])
def card_due_14_days(filters=None):
	return _card("due_14_days")


@frappe.whitelist(methods=["GET", "POST"])
def card_needs_waiting(filters=None):
	return _card("needs_waiting")


@frappe.whitelist(methods=["GET", "POST"])
def card_default_wedding(filters=None):
	"""Text card: which wedding the other cards are showing (the default wedding)."""
	_require_role(*ALL_ROLES)
	totals = wedding_totals()
	return totals.get("title") or totals.get("wedding") or _("No wedding yet")


@frappe.whitelist(methods=["GET", "POST"])
def card_days_to_wedding(filters=None):
	return _card("days_to_wedding")


# --- 13: need to cost item --------------------------------------------------


@frappe.whitelist(methods=["POST"])
def create_cost_item_from_need(need: str):
	_require_role(*ADMIN_ROLES)
	doc = frappe.get_doc("Wedding Need", need)
	doc.check_permission("write")
	doc.lock()
	try:
		doc.reload()
		if doc.status != "Approved":
			frappe.throw(_("Only an Approved need can become a cost item."))
		if doc.cost_item:
			frappe.throw(_("This need already has a cost item: {0}.").format(doc.cost_item))
		item = frappe.get_doc(
			{
				"doctype": "Wedding Cost Item",
				"title": doc.item_name,
				"wedding": doc.wedding,
				"category": doc.category,
				"estimate": doc.expected_total,
				"status": "Idea",
			}
		).insert()
		frappe.db.set_value("Wedding Need", doc.name, "cost_item", item.name, update_modified=False)
	finally:
		doc.unlock()
	return {"cost_item": item.name}


# --- 14 to 16: demo data ----------------------------------------------------


@frappe.whitelist(methods=["GET", "POST"])
def demo_status():
	_require_role(*ADMIN_ROLES)
	rows = frappe.get_list("Wedding", filters={"is_demo": 1}, fields=["name"], limit=1)
	return {"loaded": bool(rows), "wedding": rows[0].name if rows else None}


def _demo_loader():
	try:
		from wedding_planner.demo import loader
	except ImportError:
		frappe.throw(_("Demo data is not available in this installation."))
	return loader


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=3600, methods=["POST"], ip_based=False, user_based=True)
def load_demo_data():
	_require_role(*ADMIN_ROLES)
	return _demo_loader().load()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=3600, methods=["POST"], ip_based=False, user_based=True)
def remove_demo_data():
	_require_role(*ADMIN_ROLES)
	return _demo_loader().remove()
