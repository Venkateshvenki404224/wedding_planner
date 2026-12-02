import frappe
from frappe import _

from wedding_planner import money
from wedding_planner.wedding_planner.report import col, empty, live_payments, resolve_wedding


def _columns():
    cols = [col("Paid by", "payer", "Data", 160), col("Payments", "count", "Int", 80)]
    for m in money.PAYMENT_MODES:
        cols.append(col(m, frappe.scrub(m), "Currency", 90))
    cols.append(col("Total", "total", "Currency", 110))
    return cols


def execute(filters=None):
    wedding = resolve_wedding(filters)
    if not wedding:
        return (_columns(), *empty()[1:])

    rows = money.payer_rows(live_payments(wedding, filters))
    data = []
    for r in rows:
        d = {"payer": r["payer"], "count": r["count"], "total": r["total"]}
        for m in money.PAYMENT_MODES:
            d[frappe.scrub(m)] = r[m]
        data.append(d)
    if data:
        total = {"payer": _("Total"), "count": sum(d["count"] for d in data)}
        for k in [frappe.scrub(m) for m in money.PAYMENT_MODES] + ["total"]:
            total[k] = money._n(sum(d[k] for d in data))
        chart = {
            "data": {
                "labels": [d["payer"] for d in data],
                "datasets": [{"name": _("Total"), "values": [d["total"] for d in data]}],
            },
            "type": "bar",
        }
        data.append(total)
    else:
        chart = None
    return _columns(), data, None, chart, None
