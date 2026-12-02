import frappe


def execute():
	"""Reload the shipped Desk records changed after first release (full-figure cards, sidebar)."""
	for folder in (
		"total_budget", "estimated", "committed", "paid", "balance_to_pay", "budget_left",
		"categories_over_budget", "due_in_next_14_days", "needs_waiting_for_approval",
	):
		frappe.reload_doc("wedding_planner", "number_card", folder, force=True)
	frappe.reload_doc("wedding_planner", "workspace", "wedding_planner", force=True)
	frappe.reload_doc("wedding_planner", "sidebar", "wedding_planner", force=True)
