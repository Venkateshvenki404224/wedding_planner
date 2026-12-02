"""The money definitions of Wedding Planner as pure functions.

No database access and no frappe import except ``frappe.utils.flt``. Rows are
plain dicts (for example the rows a report query returns); nothing here is trusted to
come from the client, callers pass server-read rows.

Definitions (plan section 2.6):
  Estimated      = sum of estimate over items not Cancelled
  Committed      = sum of agreed_amount over items Booked or Paid
  Paid           = sum of paid_amount over items not Cancelled
  Balance to pay = sum of balance over Booked items
  Expected cost  = sum of item_expected_cost over items not Cancelled
  Budget left    = budget - expected cost
  Over budget    = category expected cost > allocated, and allocated > 0
  Due in 14 days = balance of Booked items with balance > 0 and
                   balance_due_date <= today + 14 (overdue included)
"""

import datetime
from decimal import ROUND_HALF_UP, Decimal

from frappe.utils import flt

CANCELLED = "Cancelled"
BOOKED = "Booked"
PAID = "Paid"
DUE_WINDOW_DAYS = 14
PAYMENT_MODES = ("Cash", "UPI", "Bank transfer", "Card", "Cheque", "Other")


def _n(value):
    """Number from None, str, int, float or Decimal, rounded half-up to 2 places.

    flt(x, 2) is not used: with a precision it reads site settings and returns
    0.0 when no site is initialised, which would make these functions untestable.
    """
    return float(Decimal(str(flt(value))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _to_date(value):
    """date from date, datetime or 'YYYY-MM-DD[ ...]' text; None when empty or bad."""
    if not value:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


# --- one item ---------------------------------------------------------------


def item_expected_cost(estimate, agreed_amount):
    """agreed_amount if it is > 0, else estimate."""
    agreed = _n(agreed_amount)
    return agreed if agreed > 0 else _n(estimate)


def item_payment_state(agreed_amount, paid_amount):
    """Unpaid / Part paid / Paid / Overpaid."""
    agreed, paid = _n(agreed_amount), _n(paid_amount)
    if paid == 0:
        return "Unpaid"
    if agreed > 0 and paid > agreed:
        return "Overpaid"
    if agreed > 0 and paid == agreed:
        return "Paid"
    return "Part paid"


def item_balance(agreed_amount, paid_amount, status):
    """0 for Cancelled items or agreed = 0; else max(agreed - paid, 0)."""
    agreed = _n(agreed_amount)
    if status == CANCELLED or agreed <= 0:
        return 0.0
    return max(_n(agreed - _n(paid_amount)), 0.0)


def item_auto_status(status, agreed_amount, paid_amount):
    """Booked -> Paid when paid >= agreed > 0; Paid -> Booked when that stops
    being true. Every other status is returned unchanged."""
    fully_paid = _n(agreed_amount) > 0 and _n(paid_amount) >= _n(agreed_amount)
    if status == BOOKED and fully_paid:
        return PAID
    if status == PAID and not fully_paid:
        return BOOKED
    return status


def need_expected_total(quantity, expected_each):
    """quantity x expected amount each, rounded to 2."""
    return _n(Decimal(str(flt(quantity))) * Decimal(str(flt(expected_each))))


# --- budget split -----------------------------------------------------------


def split_budget(total_budget, percents):
    """Split a budget by [(category, percent)].

    Returns [(category, amount)] in the same order, amounts rounded to 2. When
    the percentages sum to 100 the last row absorbs the rounding difference so
    the amounts add up to the total exactly; otherwise nothing is absorbed.
    """
    total = _n(total_budget)
    rows = [(cat, flt(pct)) for cat, pct in percents]
    amounts = [_n(Decimal(str(total)) * Decimal(str(pct)) / 100) for _cat, pct in rows]
    if rows and round(sum(pct for _c, pct in rows), 6) == 100:
        # work in whole paise so the difference is exact
        paise = [round(a * 100) for a in amounts[:-1]]
        amounts[-1] = (round(total * 100) - sum(paise)) / 100
    return [(cat, amt) for (cat, _pct), amt in zip(rows, amounts)]


# --- aggregates -------------------------------------------------------------


def _live(items):
    return [i for i in items or [] if i.get("status") != CANCELLED]


def _item_balance(i):
    return item_balance(i.get("agreed_amount"), i.get("paid_amount"), i.get("status"))


def _sums(items):
    live = _live(items)
    return {
        "estimated": _n(sum(_n(i.get("estimate")) for i in live)),
        "committed": _n(
            sum(_n(i.get("agreed_amount")) for i in live if i.get("status") in (BOOKED, PAID))
        ),
        "paid": _n(sum(_n(i.get("paid_amount")) for i in live)),
        "balance_to_pay": _n(
            sum(_item_balance(i) for i in live if i.get("status") == BOOKED)
        ),
        "expected_cost": _n(
            sum(item_expected_cost(i.get("estimate"), i.get("agreed_amount")) for i in live)
        ),
    }


def category_rows(budget_rows, items):
    """One dict per category: budget rows first (their order), then categories
    that only appear on items (allocated 0, "No budget set").

    over_under = expected_cost - allocated (positive means over budget).
    over_budget = expected_cost > allocated and allocated > 0.
    """
    allocated = {}
    order = []
    for row in budget_rows or []:
        cat = row.get("category")
        if cat not in allocated:
            order.append(cat)
            allocated[cat] = 0.0
        allocated[cat] = _n(allocated[cat] + _n(row.get("allocated")))
    by_cat = {}
    for i in items or []:
        cat = i.get("category")
        if cat not in allocated and cat not in by_cat:
            order.append(cat)
        by_cat.setdefault(cat, []).append(i)

    out = []
    for cat in order:
        s = _sums(by_cat.get(cat, []))
        alloc = allocated.get(cat, 0.0)
        out.append(
            {
                "category": cat,
                "allocated": alloc,
                **s,
                "over_under": _n(s["expected_cost"] - alloc),
                "over_budget": alloc > 0 and s["expected_cost"] > alloc,
            }
        )
    return out


def payer_rows(payments):
    """One dict per payer: payer, count, one key per payment mode, total.

    Payer is the row's ``payer`` (display name), falling back to paid_by_user,
    paid_by_name, then "Unknown". Callers pass payments of non-Cancelled items
    only. Modes outside PAYMENT_MODES are counted under "Other". Sorted by
    total descending, then name.
    """
    rows = {}
    for p in payments or []:
        who = p.get("payer") or p.get("paid_by_user") or p.get("paid_by_name") or "Unknown"
        r = rows.setdefault(
            who, {"payer": who, "count": 0, **{m: 0.0 for m in PAYMENT_MODES}, "total": 0.0}
        )
        mode = p.get("mode") if p.get("mode") in PAYMENT_MODES else "Other"
        amt = _n(p.get("amount"))
        r["count"] += 1
        r[mode] = _n(r[mode] + amt)
        r["total"] = _n(r["total"] + amt)
    return sorted(rows.values(), key=lambda r: (-r["total"], r["payer"]))


def wedding_totals(wedding_row, budget_rows, items, needs_waiting, today):
    """The totals dict of plan section 3.2; all zeros / nulls for empty input."""
    w = wedding_row or {}
    today_d = _to_date(today)
    s = _sums(items)

    budget = _n(w.get("total_budget"))
    allocated = _n(sum(_n(r.get("allocated")) for r in budget_rows or []))

    limit = today_d + datetime.timedelta(days=DUE_WINDOW_DAYS) if today_d else None
    due = 0.0
    for i in _live(items):
        if i.get("status") != BOOKED:
            continue
        bal = _item_balance(i)
        due_date = _to_date(i.get("balance_due_date"))
        if bal > 0 and due_date and limit and due_date <= limit:
            due += bal

    wedding_date = _to_date(w.get("wedding_date"))
    return {
        "wedding": w.get("name") or None,
        "title": w.get("title") or "",
        "currency": w.get("currency") or "",
        "wedding_date": wedding_date.isoformat() if wedding_date else None,
        "budget": budget,
        "allocated": allocated,
        "unallocated": _n(budget - allocated),
        "estimated": s["estimated"],
        "committed": s["committed"],
        "paid": s["paid"],
        "balance_to_pay": s["balance_to_pay"],
        "expected_cost": s["expected_cost"],
        "budget_left": _n(budget - s["expected_cost"]),
        "categories_over_budget": sum(1 for r in category_rows(budget_rows, items) if r["over_budget"]),
        "due_in_14_days": _n(due),
        "needs_waiting": int(needs_waiting or 0),
        "days_to_wedding": (wedding_date - today_d).days if wedding_date and today_d else None,
    }
