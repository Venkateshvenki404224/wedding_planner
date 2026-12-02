import frappe
from frappe import _

from wedding_planner import money
from wedding_planner.wedding_planner.report import col, empty, resolve_wedding

STATUS_ORDER = ["Requested", "Approved", "Bought", "Rejected"]


def _columns():
    return [
        col("Status", "status", "Data", 110),
        col("Category", "category", "Link", 150, "Wedding Category"),
        col("Needs", "needs", "Int", 80),
        col("Expected total", "expected_total", "Currency", 120),
        col("Approved without a cost item", "approved_no_item", "Int", 120),
    ]


def execute(filters=None):
    wedding = resolve_wedding(filters)
    if not wedding:
        return (_columns(), *empty()[1:])

    needs = frappe.get_list(
        "Wedding Need", filters={"wedding": wedding},
        fields=["name", "status", "category", "quantity", "expected_each", "expected_total", "cost_item"],
        limit_page_length=0,
    )
    groups = {}
    for n in needs:
        g = groups.setdefault((n.status, n.category), {"needs": 0, "total": 0.0, "orphans": 0})
        g["needs"] += 1
        g["total"] += money.need_expected_total(n.quantity, n.expected_each)
        if n.status == "Approved" and not n.cost_item:
            g["orphans"] += 1

    def order(k):
        s, c = k
        return (STATUS_ORDER.index(s) if s in STATUS_ORDER else 99, c or "")

    data = [
        {"status": s, "category": c, "needs": g["needs"], "expected_total": money._n(g["total"]),
         "approved_no_item": g["orphans"]}
        for (s, c), g in sorted(groups.items(), key=lambda kv: order(kv[0]))
    ]
    if data:
        data.append({
            "status": _("Total"),
            "needs": sum(d["needs"] for d in data),
            "expected_total": money._n(sum(d["expected_total"] for d in data)),
            "approved_no_item": sum(d["approved_no_item"] for d in data),
        })
    return _columns(), data, None, None, None
