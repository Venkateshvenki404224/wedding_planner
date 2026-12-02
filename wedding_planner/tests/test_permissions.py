"""Permission matrix of REQ section 5.2 over frappe.has_permission and document saves (ticket T-13).

Run on wptest.localhost only:
    benchl --site wptest.localhost run-tests --module wedding_planner.tests.test_permissions

Four actors: an admin (Wedding Admin), member one and member two (Wedding Member) and a user with
no wedding role. Users are created inside the test savepoint and rolled back. No commit is called.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import nowdate

from wedding_planner import api

ADMIN = "wpperm.admin@example.com"
M1 = "wpperm.member1@example.com"
M2 = "wpperm.member2@example.com"
NOROLE = "wpperm.norole@example.com"
DOCTYPES = ("Wedding", "Wedding Category", "Wedding Cost Item", "Wedding Payment", "Wedding Need", "Wedding Event")


def make_user(email, roles):
    if frappe.db.exists("User", email):
        frappe.delete_doc("User", email, force=True, ignore_permissions=True)
    user = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0],
                           "send_welcome_email": 0, "enabled": 1})
    user.insert(ignore_permissions=True)
    user.add_roles(*roles)
    frappe.clear_cache(user=email)


class TestPermissionMatrix(IntegrationTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        frappe.db.savepoint("t_perm")
        make_user(ADMIN, ["Wedding Admin"])
        make_user(M1, ["Wedding Member"])
        make_user(M2, ["Wedding Member"])
        make_user(NOROLE, ["Report Manager"])
        self.category = frappe.get_doc({"doctype": "Wedding Category", "category_name": "ZZ Perm Category",
                                        "default_percent": 5, "is_active": 1}).insert().name
        self.wedding = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Perm Wedding",
                                       "total_budget": 100000}).insert().name

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="t_perm")

    # helpers
    def as_user(self, user):
        frappe.set_user(user)

    def item(self, user, title="ZZ item"):
        self.as_user(user)
        return frappe.get_doc({"doctype": "Wedding Cost Item", "title": title, "wedding": self.wedding,
                               "category": self.category, "estimate": 1000}).insert().name

    def payment(self, user, item, note="ZZ pay"):
        self.as_user(user)
        return frappe.get_doc({"doctype": "Wedding Payment", "cost_item": item, "amount": 100,
                               "payment_date": nowdate(), "mode": "Cash", "note": note}).insert().name

    def need(self, user, **kw):
        self.as_user(user)
        return frappe.get_doc({"doctype": "Wedding Need", "item_name": "ZZ need", "wedding": self.wedding,
                               "category": self.category, "quantity": 2, "expected_each": 500, **kw}).insert().name

    def can(self, user, doctype, ptype, doc=None):
        self.as_user(user)
        return bool(frappe.has_permission(doctype, ptype, doc=doc, user=user))

    def refused(self, fn):
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            fn()

    def denied(self, fn):
        with self.assertRaises(frappe.PermissionError):
            fn()

    # no-role user
    def test_norole_has_nothing(self):
        for dt in DOCTYPES:
            for ptype in ("read", "create", "write", "delete"):
                self.assertFalse(self.can(NOROLE, dt, ptype), f"{dt} {ptype}")
        self.assertFalse(self.can(NOROLE, "Wedding Planner Settings", "read"))
        item = self.item(M1)
        self.assertFalse(self.can(NOROLE, "Wedding Cost Item", "read", item))
        self.as_user(NOROLE)
        for name in ["get_default_wedding", "wedding_totals", "demo_status"] + \
                [n for n in dir(api) if n.startswith("card_")]:
            self.denied(getattr(api, name))
        self.denied(lambda: api.create_cost_item_from_need("x"))
        self.denied(api.load_demo_data)
        self.denied(api.remove_demo_data)

    def test_norole_reports(self):
        from frappe.desk.query_report import run
        for report in ("Budget by Category", "Paid by Person", "Outstanding Payments", "Needs Summary",
                       "Payments by Month"):
            self.as_user(NOROLE)
            self.denied(lambda: run(report, {}))
            self.as_user(M1)
            self.assertTrue(run(report, {}) is not None)

    # wedding and category
    def test_wedding_rights(self):
        for ptype, expected in (("read", True), ("create", False), ("write", False), ("delete", False)):
            self.assertEqual(self.can(M1, "Wedding", ptype, self.wedding), expected, ptype)
            self.assertEqual(self.can(M2, "Wedding", ptype, self.wedding), expected, ptype)
        for ptype in ("read", "create", "write", "delete"):
            self.assertTrue(self.can(ADMIN, "Wedding", ptype, self.wedding), ptype)

    def test_member_cannot_change_wedding_fields(self):
        for field, value in (("total_budget", 1), ("status", "Archived"), ("is_default", 1), ("title", "x")):
            self.as_user(M1)
            doc = frappe.get_doc("Wedding", self.wedding)
            doc.set(field, value)
            self.denied(doc.save)
        frappe.set_user("Administrator")
        stored = frappe.db.get_value("Wedding", self.wedding, ["total_budget", "status", "is_default"], as_dict=True)
        self.assertEqual((stored.total_budget, stored.status, stored.is_default), (100000, "Planning", stored.is_default))

    def test_admin_changes_budget(self):
        self.as_user(ADMIN)
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.total_budget = 120000
        doc.save()
        self.assertEqual(frappe.db.get_value("Wedding", self.wedding, "total_budget"), 120000)

    def test_category_rights(self):
        for user, rights in ((M1, (True, False, False, False)), (M2, (True, False, False, False)),
                             (ADMIN, (True, True, True, True))):
            got = tuple(self.can(user, "Wedding Category", p, self.category) for p in ("read", "create", "write", "delete"))
            self.assertEqual(got, rights, user)

    # cost items
    def test_item_rules(self):
        i1 = self.item(M1, "ZZ item one")
        i2 = self.item(M2, "ZZ item two")
        self.assertTrue(self.can(M2, "Wedding Cost Item", "read", i1))
        self.assertTrue(self.can(M1, "Wedding Cost Item", "write", i1))
        self.assertTrue(self.can(M1, "Wedding Cost Item", "delete", i1))
        self.assertFalse(self.can(M2, "Wedding Cost Item", "write", i1))
        self.assertFalse(self.can(M2, "Wedding Cost Item", "delete", i1))
        self.assertTrue(self.can(ADMIN, "Wedding Cost Item", "write", i2))
        self.as_user(M2)
        doc = frappe.get_doc("Wedding Cost Item", i1)
        doc.notes = "hijack"
        self.denied(doc.save)
        self.denied(lambda: frappe.delete_doc("Wedding Cost Item", i1))
        self.as_user(ADMIN)
        doc = frappe.get_doc("Wedding Cost Item", i2)
        doc.notes = "admin edit"
        doc.save()

    def test_item_with_payments_cannot_be_deleted(self):
        i1 = self.item(M1)
        self.payment(M1, i1)
        for user in (M1, ADMIN):
            self.as_user(user)
            with self.assertRaises(frappe.ValidationError):
                frappe.delete_doc("Wedding Cost Item", i1)

    def test_computed_fields_do_not_persist(self):
        i1 = self.item(M1)
        self.as_user(M1)
        doc = frappe.get_doc("Wedding Cost Item", i1)
        doc.paid_amount = 99999
        doc.expected_cost = 99999
        doc.save()
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.get_value("Wedding Cost Item", i1, ["paid_amount", "expected_cost"]), (0, 1000))

    # payments
    def test_payment_rules(self):
        i1 = self.item(M1)
        p1 = self.payment(M1, i1)
        p2 = self.payment(M2, i1)  # member two pays on member one's item
        self.assertTrue(self.can(M2, "Wedding Payment", "read", p1))
        self.assertTrue(self.can(M1, "Wedding Payment", "write", p1))
        self.assertFalse(self.can(M2, "Wedding Payment", "write", p1))
        self.assertFalse(self.can(M2, "Wedding Payment", "delete", p1))
        self.assertTrue(self.can(M2, "Wedding Payment", "delete", p2))
        self.assertTrue(self.can(ADMIN, "Wedding Payment", "delete", p1))
        self.as_user(M2)
        doc = frappe.get_doc("Wedding Payment", p1)
        doc.note = "hijack"
        self.denied(doc.save)
        self.denied(lambda: frappe.delete_doc("Wedding Payment", p1))
        self.as_user(M1)
        self.assertEqual(frappe.get_doc("Wedding Cost Item", i1).paid_amount, 200)

    # needs
    def test_need_rules(self):
        n1 = self.need(M1)
        self.assertTrue(self.can(M2, "Wedding Need", "read", n1))
        self.assertTrue(self.can(M1, "Wedding Need", "write", n1))
        self.assertFalse(self.can(M2, "Wedding Need", "write", n1))
        self.assertFalse(self.can(M2, "Wedding Need", "delete", n1))
        self.refused(lambda: self.need(M1, status="Approved"))
        self.as_user(M1)
        doc = frappe.get_doc("Wedding Need", n1)
        doc.status = "Approved"
        self.refused(doc.save)
        self.as_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", n1)
        doc.status = "Approved"
        doc.save()
        self.as_user(M2)
        doc = frappe.get_doc("Wedding Need", n1)
        doc.status = "Bought"
        self.refused(doc.save)
        self.as_user(M1)
        doc = frappe.get_doc("Wedding Need", n1)
        doc.status = "Bought"
        doc.save()

    def test_create_item_from_need_is_admin_only(self):
        n1 = self.need(M1)
        for user in (M1, M2, NOROLE):
            self.as_user(user)
            self.denied(lambda: api.create_cost_item_from_need(n1))
        frappe.set_user("Administrator")
        frappe.db.set_value("Wedding Need", n1, "status", "Approved")
        self.as_user(ADMIN)
        self.assertTrue(api.create_cost_item_from_need(n1))

    # sharing (PERM-07)
    def test_share_gives_write_on_that_item_only(self):
        i1 = self.item(M1, "ZZ shared item")
        i1b = self.item(M1, "ZZ unshared item")
        self.as_user(M2)
        doc = frappe.get_doc("Wedding Cost Item", i1)
        doc.notes = "before share"
        self.denied(doc.save)
        self.as_user(ADMIN)
        frappe.share.add("Wedding Cost Item", i1, M2, read=1, write=1)
        self.as_user(M2)
        doc = frappe.get_doc("Wedding Cost Item", i1)
        doc.notes = "after share"
        doc.save()
        other = frappe.get_doc("Wedding Cost Item", i1b)
        other.notes = "still no"
        self.denied(other.save)
