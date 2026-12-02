import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from wedding_planner import money
from wedding_planner.wedding_planner.report import col, cost_items, empty, resolve_wedding


def execute(filters=None):
    wedding = resolve_wedding(filters)
    if not wedding:
        return (_columns(), *empty()[1:])

    w = frappe.get_list(
        "Wedding", filters={"name": wedding},
        fields=["name", "title", "currency", "total_budget", "wedding_date"], limit_page_length=1,
    )[0]
    budget = frappe.get_list(
        "Wedding Category Budget", parent_doctype="Wedding",
        filters={"parent": wedding, "parenttype": "Wedding"},
        fields=["category", "allocated"], order_by="idx asc", limit_page_length=0,
    )
    items = cost_items(wedding)
    rows = money.category_rows(budget, items)

    data = []
    for r in rows:
        if r["over_budget"]:
            position = "Over budget"
        elif r["allocated"] > 0:
            position = "Within budget"
        else:
            position = "No budget set"
        data.append({
            "category": r["category"], "allocated": r["allocated"], "estimated": r["estimated"],
            "committed": r["committed"], "paid": r["paid"], "balance_to_pay": r["balance_to_pay"],
            "expected_cost": r["expected_cost"], "budget_left": money._n(-r["over_under"]), "position": _(position),
        })

    keys = ("allocated", "estimated", "committed", "paid", "balance_to_pay", "expected_cost", "budget_left")
    total = {"category": _("Total"), "position": ""}
    for k in keys:
        total[k] = money._n(sum(d[k] for d in data))
    data.append(total)

    t = money.wedding_totals(w, budget, items, 0, getdate(nowdate()))
    summary = [
        {"label": _("Budget"), "value": t["budget"], "datatype": "Currency", "indicator": "Blue"},
        {"label": _("Estimated"), "value": t["estimated"], "datatype": "Currency", "indicator": "Blue"},
        {"label": _("Paid"), "value": t["paid"], "datatype": "Currency", "indicator": "Green"},
        {
            "label": _("Budget Left"), "value": t["budget_left"], "datatype": "Currency",
            "indicator": "Red" if t["budget_left"] < 0 else "Green",
        },
    ]
    body = data[:-1]
    chart = None
    if body:
        chart = {
            "data": {
                "labels": [d["category"] or _("(none)") for d in body],
                "datasets": [
                    {"name": _("Allocated"), "values": [d["allocated"] for d in body]},
                    {"name": _("Expected Cost"), "values": [d["expected_cost"] for d in body]},
                    {"name": _("Paid"), "values": [d["paid"] for d in body]},
                ],
            },
            "type": "bar",
        }
    return _columns(), data, None, chart, summary


def _columns():
    return [
        col("Category", "category", "Link", 200, "Wedding Category"),
        col("Allocated", "allocated", "Currency", 130),
        col("Estimated", "estimated", "Currency", 130),
        col("Expected Cost", "expected_cost", "Currency", 130),
        col("Budget Left", "budget_left", "Currency", 130),
        col("Paid", "paid", "Currency", 130),
        col("Balance to Pay", "balance_to_pay", "Currency", 130),
        col("Committed", "committed", "Currency", 130),
        col("Position", "position", "Data", 130),
    ]
