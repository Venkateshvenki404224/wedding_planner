import frappe
from frappe import _
from frappe.utils import date_diff, getdate, nowdate

from wedding_planner import money
from wedding_planner.wedding_planner.report import col, cost_items, empty, resolve_wedding


def _columns():
    return [
        col("Cost Item", "cost_item", "Link", 170, "Wedding Cost Item"),
        col("Balance", "balance", "Currency", 115),
        col("Due date", "due_date", "Date", 120),
        col("Days overdue", "days_overdue", "Int", 110),
        col("Agreed", "agreed", "Currency", 125),
        col("Paid", "paid", "Currency", 115),
        col("Category", "category", "Link", 120, "Wedding Category"),
        col("Vendor", "vendor_name", "Data", 120),
        col("Responsible person", "responsible_user", "Link", 150, "User"),
        col("Phone", "vendor_phone", "Data", 110),
    ]


def execute(filters=None):
    wedding = resolve_wedding(filters)
    if not wedding:
        return (_columns(), *empty()[1:])

    today = getdate(nowdate())
    data = []
    for i in cost_items(wedding):
        if i.status != money.BOOKED:
            continue
        bal = money.item_balance(i.agreed_amount, i.paid_amount, i.status)
        if bal <= 0:
            continue
        due = getdate(i.balance_due_date) if i.balance_due_date else None
        data.append({
            "cost_item": i.name, "category": i.category,
            "vendor_name": i.vendor_name, "vendor_phone": i.vendor_phone,
            "agreed": money._n(i.agreed_amount), "paid": money._n(i.paid_amount), "balance": bal,
            "due_date": due, "days_overdue": max(date_diff(today, due), 0) if due else 0,
            "responsible_user": i.responsible_user,
        })
    data.sort(key=lambda d: (d["due_date"] is None, d["due_date"] or today, d["cost_item"]))
    if data:
        data.append({
            "vendor_name": _("Total"),
            "agreed": money._n(sum(d["agreed"] for d in data)),
            "paid": money._n(sum(d["paid"] for d in data)),
            "balance": money._n(sum(d["balance"] for d in data)),
        })
    return _columns(), data, None, None, None
