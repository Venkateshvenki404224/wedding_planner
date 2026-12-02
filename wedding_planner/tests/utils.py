"""Shared helpers for the T-11 tests: three users and a small wedding fixture.

Everything runs inside a savepoint that the test rolls back. Nothing here commits and
run only on the wptest test site.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

ADMIN = "wpt11.admin@example.com"
M1 = "wpt11.member1@example.com"
M2 = "wpt11.member2@example.com"
NOROLE = "wpt11.norole@example.com"


def make_user(email, roles):
    if frappe.db.exists("User", email):
        frappe.delete_doc("User", email, force=True, ignore_permissions=True)
    user = frappe.get_doc(
        {"doctype": "User", "email": email, "first_name": email.split("@")[0],
         "send_welcome_email": 0, "enabled": 1}
    )
    user.insert(ignore_permissions=True)
    user.add_roles(*roles)
    frappe.clear_cache(user=email)


class WeddingTestCase(IntegrationTestCase):
    """setUp makes the users, one category and one wedding; tearDown rolls back."""

    SAVEPOINT = "t11"

    def setUp(self):
        frappe.set_user("Administrator")
        frappe.db.savepoint(self.SAVEPOINT)
        make_user(ADMIN, ["Wedding Admin"])
        make_user(M1, ["Wedding Member"])
        make_user(M2, ["Wedding Member"])
        make_user(NOROLE, ["Report Manager"])
        self.category = self.make_category("ZZ T11 Category")
        self.wedding = self.make_wedding("ZZ T11 Wedding")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point=self.SAVEPOINT)

    def make_category(self, name, percent=10, active=1):
        frappe.set_user("Administrator")
        return frappe.get_doc({"doctype": "Wedding Category", "category_name": name,
                               "default_percent": percent, "is_active": active}).insert().name

    def make_wedding(self, title, budget=100000, **kw):
        frappe.set_user("Administrator")
        return frappe.get_doc({"doctype": "Wedding", "title": title, "total_budget": budget, **kw}).insert().name

    def item(self, user=ADMIN, wedding=None, **kw):
        frappe.set_user(user)
        values = {"doctype": "Wedding Cost Item", "title": "ZZ item", "wedding": wedding or self.wedding,
                  "category": self.category, "estimate": 1000}
        values.update(kw)
        return frappe.get_doc(values).insert()

    def payment(self, item, amount=100, user=ADMIN, **kw):
        frappe.set_user(user)
        values = {"doctype": "Wedding Payment", "cost_item": item, "amount": amount,
                  "payment_date": nowdate(), "mode": "Cash", "paid_by_name": "ZZ Payer"}
        values.update(kw)
        return frappe.get_doc(values).insert()

    def need(self, user=M1, **kw):
        frappe.set_user(user)
        values = {"doctype": "Wedding Need", "item_name": "ZZ need", "wedding": self.wedding,
                  "category": self.category, "quantity": 2, "expected_each": 500}
        values.update(kw)
        return frappe.get_doc(values).insert()

    def db(self, doctype, name, field):
        frappe.set_user("Administrator")
        return frappe.db.get_value(doctype, name, field)

    def refused(self, fn):
        with self.assertRaises(frappe.ValidationError):
            fn()

    def denied(self, fn):
        with self.assertRaises(frappe.PermissionError):
            fn()


def yesterday():
    return add_days(nowdate(), -1)


def tomorrow():
    return add_days(nowdate(), 1)
