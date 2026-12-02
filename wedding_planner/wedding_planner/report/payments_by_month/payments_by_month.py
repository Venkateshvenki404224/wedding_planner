import frappe
from frappe import _
from frappe.utils import getdate

from wedding_planner import money
from wedding_planner.wedding_planner.report import col, empty, live_payments, resolve_wedding


def _columns():
    return [
        col("Month", "month", "Data", 120),
        col("Payments", "count", "Int", 90),
        col("Amount", "amount", "Currency", 130),
    ]


def execute(filters=None):
    wedding = resolve_wedding(filters)
    if not wedding:
        return (_columns(), *empty()[1:])

    months = {}
    for p in live_payments(wedding):
        if not p.payment_date:
            continue
        d = getdate(p.payment_date)
        m = months.setdefault(d.strftime("%Y-%m"), {"count": 0, "amount": 0.0})
        m["count"] += 1
        m["amount"] += money._n(p.amount)
    data = [
        {
            "month": getdate(k + "-01").strftime("%b %Y"),
            "count": v["count"],
            "amount": money._n(v["amount"]),
        }
        for k, v in sorted(months.items())
    ]
    chart = None
    if data:
        chart = {
            "data": {
                "labels": [d["month"] for d in data],
                "datasets": [{"name": _("Amount"), "values": [d["amount"] for d in data]}],
            },
            "type": "line",
        }
        data.append({
            "month": _("Total"), "count": sum(d["count"] for d in data),
            "amount": money._n(sum(d["amount"] for d in data)),
        })
    return _columns(), data, None, chart, None
