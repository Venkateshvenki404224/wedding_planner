"""Item totals derived from payments (plan 2.6). The only writer of the computed item
fields outside the item's own validate."""

import frappe
from frappe.utils import flt

from wedding_planner import money


def sum_payments(cost_item: str) -> float:
	rows = frappe.get_all(
		"Wedding Payment", filters={"cost_item": cost_item}, fields=["amount"], limit_page_length=0
	)
	return flt(sum(flt(r.amount) for r in rows), 2)


def recompute_item(cost_item: str | None) -> None:
	"""Write paid_amount, balance, payment_state and the automatic status. Safe to call twice."""
	if not cost_item:
		return
	row = frappe.db.get_value(
		"Wedding Cost Item", cost_item, ["agreed_amount", "status"], as_dict=True, for_update=True
	)
	if not row:
		return
	agreed = flt(row.agreed_amount)
	paid = sum_payments(cost_item)
	status = money.item_auto_status(row.status, agreed, paid)
	frappe.db.set_value(
		"Wedding Cost Item",
		cost_item,
		{
			"paid_amount": paid,
			"balance": money.item_balance(agreed, paid, status),
			"payment_state": money.item_payment_state(agreed, paid),
			"status": status,
		},
		update_modified=False,
	)

