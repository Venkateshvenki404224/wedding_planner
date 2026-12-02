"""Load, remove and reset the demo data (plan section 6).

``load()`` and ``remove()`` are called by the two whitelisted methods in api.py after
their role check. They run as the signed-in user with plain ``insert()``, ``save()`` and
``frappe.delete_doc()``: every save goes through the controllers and the permission
check of the caller. Nothing here bypasses a permission or writes with raw SQL.

``reset()`` is for QA and the command line only (not whitelisted):
``bench --site <site> execute wedding_planner.demo.loader.reset``.
"""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from wedding_planner.defaults import sync_default_wedding
from wedding_planner.demo import data
from wedding_planner.install import DEFAULT_CATEGORIES

SAVEPOINT = "wp_demo_load"
CHILD_ORDER = ("Wedding Payment", "Wedding Need", "Wedding Cost Item", "Wedding Event")


# --- load ---------------------------------------------------------------------


def load():
    """Create the demo wedding with its events, cost items, payments and needs.

    Refuses (and creates nothing) when an is_demo wedding exists, or when any wedding
    already has the demo title. Any error rolls the whole load back.
    """
    _refuse_if_present()
    categories = _categories()
    frappe.db.savepoint(SAVEPOINT)
    try:
        counts = _load(categories)
    except Exception:
        frappe.db.rollback(save_point=SAVEPOINT)
        raise
    sync_default_wedding()
    # Rules warn while the table is loaded row by row (an item can pass a budget, a later
    # one balances it); those toasts would only confuse the admin who clicked the button.
    frappe.clear_messages()
    return counts


def _refuse_if_present():
    demo = frappe.get_list("Wedding", filters={"is_demo": 1}, fields=["name"], limit=1)
    if demo:
        frappe.throw(
            _("Demo data is already loaded ({0}). Remove it first.").format(demo[0].name)
        )
    if frappe.db.exists("Wedding", data.DEMO_TITLE):
        frappe.throw(
            _("A wedding named '{0}' already exists. Rename or delete it, then load the demo again.").format(
                data.DEMO_TITLE
            )
        )


def _categories():
    rows = frappe.get_list(
        "Wedding Category",
        filters={"is_active": 1},
        fields=["name", "default_percent"],
        order_by="creation asc, name asc",
        limit=100,
    )
    if not rows:
        frappe.throw(_("There is no active category. Add a category, then load the demo again."))
    # The default categories that still exist come first, in their default order, so the
    # demo looks the same on every site; renamed or added ones follow in creation order.
    position = {name: i for i, (name, _percent) in enumerate(DEFAULT_CATEGORIES)}
    rows.sort(key=lambda r: position.get(r.name, len(position)))  # stable sort
    return rows


def _cat(categories, number):
    """The category of a table row: the n-th active category (wraps if fewer than 15)."""
    return categories[number % len(categories)].name


def _insert(doc):
    doc.is_demo = 1
    doc.insert()
    return doc


def _load(categories):
    today = getdate(nowdate())
    user = frappe.session.user
    wedding = _insert_wedding(categories, today)

    events = []
    for event_name, days in data.EVENTS:
        events.append(
            _insert(
                frappe.get_doc(
                    {
                        "doctype": "Wedding Event",
                        "event_name": event_name,
                        "wedding": wedding.name,
                        "event_date": add_days(today, days),
                        "venue_note": "Sample venue, not a real place.",
                    }
                )
            )
        )

    items = {}  # table number -> cost item name
    for no, title, cat, status, estimate, agreed, due, _pt, _pc, need in data.ITEMS:
        if need is not None:
            continue  # created from its need below
        ev = data.EVENT_OF_CAT.get(cat)
        vendor = data.VENDOR_OF_CAT.get(cat)
        # Paid is reached through payments; Cancelled is set after the payments.
        first_status = {"Paid": "Booked", "Cancelled": "Idea"}.get(status, status)
        doc = frappe.get_doc(
            {
                "doctype": "Wedding Cost Item",
                "wedding": wedding.name,
                "title": title,
                "category": _cat(categories, cat),
                "estimate": estimate,
                "agreed_amount": agreed,
                "status": first_status,
                "event": events[ev].name if ev is not None else None,
                "responsible_user": user if status in ("Booked", "Paid") else None,
                "balance_due_date": add_days(today, due) if due is not None else None,
                "vendor_name": vendor if status != "Idea" else None,
                "vendor_phone": "+91 00000 000%02d" % no if vendor and status != "Idea" else None,
            }
        )
        items[no] = _insert(doc).name

    payments = _load_payments(items, today)

    for no, _t, _c, status, *_rest in data.ITEMS:
        if status == "Cancelled":
            doc = frappe.get_doc("Wedding Cost Item", items[no])
            doc.status = "Cancelled"
            doc.save()

    need_count = _load_needs(wedding, categories, today, items)
    return {
        "wedding": wedding.name,
        "events": len(events),
        "items": len(items),
        "payments": payments,
        "needs": need_count,
    }


def _insert_wedding(categories, today):
    total = data.TOTAL_BUDGET
    rows = [
        {"category": c.name, "allocated": round(total * (c.default_percent or 0) / 100, 2)}
        for c in categories
        if (c.default_percent or 0) > 0
    ]
    # The last row takes the rounding difference when the percents add up to 100.
    if rows and round(sum(c.default_percent or 0 for c in categories), 2) == 100:
        rows[-1]["allocated"] = round(total - sum(r["allocated"] for r in rows[:-1]), 2)
    other_planning = frappe.get_list(
        "Wedding", filters={"status": "Planning"}, fields=["name"], limit=1
    )
    doc = frappe.get_doc(
        {
            "doctype": "Wedding",
            "title": data.DEMO_TITLE,
            "wedding_date": add_days(today, data.WEDDING_DAYS_AHEAD),
            "total_budget": total,
            "status": "Planning",
            "is_default": 0 if other_planning else 1,
            "category_budgets": rows,
            "notes": data.WEDDING_NOTE,
        }
    )
    return _insert(doc)


def _load_payments(items, today):
    user_name = frappe.session.user
    count = 0
    for p in data.payment_plan():
        doc = frappe.get_doc(
            {
                "doctype": "Wedding Payment",
                "cost_item": items[p["item_no"]],
                "amount": p["amount"],
                "payment_date": add_days(today, -p["days_ago"]),
                "mode": p["mode"],
                "reference": p["reference"],
                "paid_by_user": None if p["payer_name"] else user_name,
                "paid_by_name": p["payer_name"],
            }
        )
        _insert(doc)
        count += 1
    return count


def _load_needs(wedding, categories, today, items):
    """Needs go in Requested, then a second save moves them to their final status.
    The three "Approved item" needs get their cost item from create_cost_item_from_need."""
    from wedding_planner.api import create_cost_item_from_need

    row_of_need = {r[9]: r[0] for r in data.ITEMS if r[9] is not None}
    for index, (name, cat, qty, each, final, days, reason) in enumerate(data.NEEDS):
        need = _insert(
            frappe.get_doc(
                {
                    "doctype": "Wedding Need",
                    "wedding": wedding.name,
                    "item_name": name,
                    "category": _cat(categories, cat),
                    "quantity": qty,
                    "expected_each": each,
                    "needed_by": add_days(today, days),
                    "status": "Requested",
                }
            )
        )
        if final in ("Approved", "Approved item", "Bought"):
            need.status = "Approved"
            need.decision_reason = reason
            need.save()
        elif final == "Rejected":
            need.status = "Rejected"
            need.decision_reason = reason
            need.save()
        if final == "Approved item":
            result = create_cost_item_from_need(need.name)
            item_name = result["cost_item"] if isinstance(result, dict) else result
            item = frappe.get_doc("Wedding Cost Item", item_name)
            item.is_demo = 1
            item.save()
            items[row_of_need[index]] = item_name
        if final == "Bought":
            need.reload()
            need.status = "Bought"
            need.save()
    return len(data.NEEDS)


# --- remove -------------------------------------------------------------------


def remove():
    """Delete every is_demo row (payments, needs, items, events, weddings).

    A parent that a record that is not demo still points at is kept, its is_demo is
    cleared (a normal save as the caller) and its name is returned under ``kept``.
    Categories are never touched.
    """
    deleted = {"payments": 0, "needs": 0, "items": 0, "events": 0, "weddings": 0}
    kept = []

    for name in _demo_names("Wedding Payment"):
        frappe.delete_doc("Wedding Payment", name)
        deleted["payments"] += 1

    for name in _demo_names("Wedding Need"):
        frappe.delete_doc("Wedding Need", name)
        deleted["needs"] += 1

    for name in _demo_names("Wedding Cost Item"):
        if frappe.get_list(
            "Wedding Payment", filters={"cost_item": name}, fields=["name"], limit=1
        ) or frappe.get_list("Wedding Need", filters={"cost_item": name}, fields=["name"], limit=1):
            _clear_demo("Wedding Cost Item", name)
            kept.append(name)
            continue
        frappe.delete_doc("Wedding Cost Item", name)
        deleted["items"] += 1

    for name in _demo_names("Wedding Event"):
        if frappe.get_list("Wedding Cost Item", filters={"event": name}, fields=["name"], limit=1):
            _clear_demo("Wedding Event", name)
            kept.append(name)
            continue
        frappe.delete_doc("Wedding Event", name)
        deleted["events"] += 1

    for name in _demo_names("Wedding"):
        if _points_at(name):
            _clear_demo("Wedding", name)
            kept.append(name)
            continue
        frappe.delete_doc("Wedding", name)
        deleted["weddings"] += 1

    sync_default_wedding()
    message = _("Demo data removed.")
    if kept:
        message = _(
            "Demo data removed. {0} was kept because it holds records that are not demo data. "
            "Rename the kept wedding before you load the demo again."
        ).format(", ".join(kept))
    return {"deleted": deleted, "kept": kept, "message": message}


def _demo_names(doctype):
    return [
        r.name
        for r in frappe.get_list(
            doctype,
            filters={"is_demo": 1},
            fields=["name"],
            order_by="creation asc",
            limit=0,
        )
    ]


def _clear_demo(doctype, name):
    doc = frappe.get_doc(doctype, name)
    doc.is_demo = 0
    doc.save()


def _points_at(wedding):
    for doctype in CHILD_ORDER:
        if frappe.get_list(doctype, filters={"wedding": wedding}, fields=["name"], limit=1):
            return True
    return False


# --- reset (QA and command line only) -------------------------------------------


def reset():
    """Bring the site back to the demo state: purge the demo wedding, then load again.

    Deletes every payment, need, cost item and event of the wedding named like the demo
    wedding (demo or not), then that wedding, then any other is_demo rows, then loads.
    Prints what it deleted. Not whitelisted; no button calls it.
    """
    deleted = {"payments": 0, "needs": 0, "items": 0, "events": 0, "weddings": 0}
    if frappe.db.exists("Wedding", data.DEMO_TITLE):
        name = data.DEMO_TITLE
        items = _names("Wedding Cost Item", {"wedding": name})
        payments = _names("Wedding Payment", {"wedding": name})
        if items:
            payments += [
                p for p in _names("Wedding Payment", {"cost_item": ["in", items]}) if p not in payments
            ]
        for p in payments:
            frappe.delete_doc("Wedding Payment", p)
        for n in _names("Wedding Need", {"wedding": name}):
            frappe.delete_doc("Wedding Need", n)
            deleted["needs"] += 1
        for i in items:
            frappe.delete_doc("Wedding Cost Item", i)
        for e in _names("Wedding Event", {"wedding": name}):
            frappe.delete_doc("Wedding Event", e)
            deleted["events"] += 1
        frappe.delete_doc("Wedding", name)
        deleted["payments"] = len(payments)
        deleted["items"] = len(items)
        deleted["weddings"] = 1
    other = remove()
    for key, value in other["deleted"].items():
        deleted[key] += value
    print("reset: deleted " + ", ".join("%s %d" % (k, v) for k, v in deleted.items()))
    if other["kept"]:
        print("reset: kept (not demo, not on the demo wedding): " + ", ".join(other["kept"]))
    result = load()
    print("reset: loaded " + ", ".join("%s %s" % (k, v) for k, v in result.items()))
    return {"deleted": deleted, "kept": other["kept"], "loaded": result}


def _names(doctype, filters):
    return [
        r.name
        for r in frappe.get_list(
            doctype, filters=filters, fields=["name"], order_by="creation asc", limit=0
        )
    ]
