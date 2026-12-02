"""Shared helpers for the five Script Reports (plan section 3.3).

Request code reads rows with frappe.get_list and explicit fields only.
"""

import frappe
from frappe import _

REPORT_ROLES = ("Wedding Admin", "Wedding Member", "System Manager")
NO_WEDDING = "No wedding yet. Create one from the Wedding Planner workspace."


def require_role():
    if not set(frappe.get_roles()) & set(REPORT_ROLES):
        frappe.throw(_("You need the Wedding Member or Wedding Admin role to open this report."), frappe.PermissionError)


def default_wedding_name():
    """Default wedding: wedding_planner.defaults when present, else the ticked default, else the newest."""
    try:
        from wedding_planner import defaults  # noqa: PLC0415

        name = defaults.get_default_wedding_name()
        if name:
            return name
    except (ImportError, AttributeError):
        pass
    rows = frappe.get_list(
        "Wedding",
        fields=["name"],
        order_by="is_default desc, modified desc",
        limit_page_length=1,
    )
    return rows[0].name if rows else None


def resolve_wedding(filters):
    """Role check, then the wedding from the filter or the default. Returns name or None."""
    require_role()
    name = (filters or {}).get("wedding") or default_wedding_name()
    if not name:
        return None
    frappe.has_permission("Wedding", "read", doc=name, throw=True)
    return name


def col(label, fieldname, fieldtype="Data", width=120, options=None):
    c = {"label": _(label), "fieldname": fieldname, "fieldtype": fieldtype, "width": width}
    if fieldtype == "Currency":
        c["precision"] = 2
    if options:
        c["options"] = options
    return c


def empty():
    """The zero-wedding result: no rows and the message of plan section 3.3."""
    return [], [], _(NO_WEDDING), None, None


def cost_items(wedding, fields=None):
    fields = fields or [
        "name", "title", "category", "status", "estimate", "agreed_amount",
        "paid_amount", "balance_due_date", "vendor_name", "vendor_phone", "responsible_user",
    ]
    return frappe.get_list(
        "Wedding Cost Item", filters={"wedding": wedding}, fields=fields,
        order_by="creation asc", limit_page_length=0,
    )


def live_payments(wedding, filters=None):
    """Payments of the wedding whose cost item is not Cancelled (same rule as the Paid card)."""
    cancelled = {
        r.name
        for r in frappe.get_list(
            "Wedding Cost Item", filters={"wedding": wedding, "status": "Cancelled"},
            fields=["name"], limit_page_length=0,
        )
    }
    flt = {"wedding": wedding}
    f = filters or {}
    if f.get("from_date") and f.get("to_date"):
        flt["payment_date"] = ["between", [f["from_date"], f["to_date"]]]
    elif f.get("from_date"):
        flt["payment_date"] = [">=", f["from_date"]]
    elif f.get("to_date"):
        flt["payment_date"] = ["<=", f["to_date"]]
    rows = frappe.get_list(
        "Wedding Payment", filters=flt,
        fields=["name", "cost_item", "amount", "payment_date", "mode", "payer", "paid_by_user", "paid_by_name"],
        order_by="payment_date asc, creation asc", limit_page_length=0,
    )
    return [r for r in rows if r.cost_item not in cancelled]
