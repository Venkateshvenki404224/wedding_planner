"""Shipped records, default categories and category rename/delete (ticket T-11).

Run on wptest.localhost only:
    benchl --site wptest.localhost run-tests --module wedding_planner.tests.test_install
"""

import frappe
from frappe.desk.query_report import run

from wedding_planner import api, install
from wedding_planner.tests.utils import ADMIN, M1, WeddingTestCase

REPORTS = ("Budget by Category", "Paid by Person", "Outstanding Payments", "Needs Summary", "Payments by Month")
CARDS = ("Total Budget", "Estimated", "Committed", "Paid", "Balance to Pay", "Budget Left",
         "Categories Over Budget", "Due in Next 14 Days", "Needs Waiting for Approval", "Wedding Shown")
TEXT_CARD_METHODS = ("card_default_wedding",)  # returns the wedding's title as plain text
CHARTS = ("Spend by Category", "Paid by Person", "Payments over Time")
DOCTYPES = ("Wedding", "Wedding Category Budget", "Wedding Category", "Wedding Event", "Wedding Cost Item",
            "Wedding Payment", "Wedding Need", "Wedding Planner Settings")
CARD_METHODS = [n for n in dir(api) if n.startswith("card_")]


class TestShippedRecords(WeddingTestCase):
    def test_doctypes_and_roles(self):
        for dt in DOCTYPES:
            self.assertTrue(frappe.db.exists("DocType", dt), dt)
            self.assertEqual(frappe.db.get_value("DocType", dt, "module"), "Wedding Planner")
        for role in ("Wedding Admin", "Wedding Member"):
            self.assertTrue(frappe.db.exists("Role", role), role)

    def test_reports(self):
        for name in REPORTS:
            row = frappe.db.get_value("Report", name, ["report_type", "is_standard", "module"], as_dict=True)
            self.assertEqual((row.report_type, row.is_standard, row.module), ("Script Report", "Yes", "Wedding Planner"), name)

    def test_cards_charts_dashboard_workspace(self):
        for name in CARDS:
            row = frappe.db.get_value("Number Card", name, ["type", "is_standard", "method", "document_type"], as_dict=True)
            self.assertTrue(row, name)
            doctype = "Wedding" if name == "Wedding Shown" else "Wedding Cost Item"
            self.assertEqual((row.type, row.is_standard, row.document_type), ("Custom", 1, doctype), name)
            self.assertTrue(row.method.startswith("wedding_planner.api.card_"), name)
            self.assertTrue(hasattr(api, row.method.rsplit(".", 1)[1]), name)
        for name in CHARTS:
            row = frappe.db.get_value("Dashboard Chart", name, ["chart_type", "is_standard", "report_name"], as_dict=True)
            self.assertTrue(row, name)
            self.assertEqual((row.chart_type, row.is_standard), ("Report", 1), name)
            self.assertIn(row.report_name, REPORTS)
        self.assertTrue(frappe.db.exists("Dashboard", "Wedding Planner"))
        ws = frappe.db.get_value("Workspace", "Wedding Planner", ["public", "module", "is_hidden"], as_dict=True)
        self.assertTrue(ws)
        self.assertEqual((ws.public, ws.module, ws.is_hidden), (1, "Wedding Planner", 0))
        roles = {r.role for r in frappe.get_doc("Workspace", "Wedding Planner").roles}
        self.assertTrue({"Wedding Admin", "Wedding Member"} <= roles)

    def test_kanban_and_list_filter(self):
        board = frappe.db.get_value("Kanban Board", "Cost Items by Status",
                                    ["reference_doctype", "field_name", "is_standard"], as_dict=True)
        self.assertTrue(board)
        self.assertEqual((board.reference_doctype, board.field_name), ("Wedding Cost Item", "status"))
        self.assertTrue(frappe.db.exists("List Filter", {"reference_doctype": "Wedding Need", "is_standard": 1}))

    def test_workspace_reaches_default_wedding_without_setup(self):
        self.assertEqual(api.wedding_totals.__name__, "wedding_totals")
        frappe.set_user(M1)
        self.assertEqual(api.wedding_totals()["wedding"], self.wedding)


class TestDefaultCategories(WeddingTestCase):
    def test_fifteen_defaults_sum_to_100(self):
        self.assertEqual(len(install.DEFAULT_CATEGORIES), 15)
        self.assertEqual(sum(p for _n, p in install.DEFAULT_CATEGORIES), 100)
        for name, percent in install.DEFAULT_CATEGORIES:
            row = frappe.db.get_value("Wedding Category", name, ["default_percent", "is_active"], as_dict=True)
            self.assertTrue(row, name)
            self.assertEqual((row.default_percent, row.is_active), (percent, 1), name)

    def test_seed_runs_twice_without_change(self):
        before = frappe.get_all("Wedding Category", fields=["name", "default_percent", "modified"], order_by="name")
        install.ensure_default_categories()
        install.ensure_default_categories()
        install.after_migrate()
        after = frappe.get_all("Wedding Category", fields=["name", "default_percent", "modified"], order_by="name")
        self.assertEqual(before, after)

    def test_seed_does_not_recreate_after_the_marker(self):
        frappe.db.set_single_value("Wedding Planner Settings", "categories_seeded", 1)
        frappe.db.delete("Wedding Category Budget")
        frappe.db.delete("Wedding Category", {"name": install.DEFAULT_CATEGORIES[0][0]})
        install.ensure_default_categories()
        self.assertFalse(frappe.db.exists("Wedding Category", install.DEFAULT_CATEGORIES[0][0]))

    def test_seed_does_not_overwrite_a_renamed_category(self):
        old = install.DEFAULT_CATEGORIES[7][0]
        frappe.db.delete("Wedding Category Budget")
        new = frappe.rename_doc("Wedding Category", old, "ZZ Priest", force=True)
        install.ensure_default_categories()
        self.assertTrue(frappe.db.exists("Wedding Category", new))
        self.assertFalse(frappe.db.exists("Wedding Category", old))


class TestNoCategories(WeddingTestCase):
    """REQ CAT-03: the owner may rename and delete every default category."""

    def clear_world(self):
        frappe.set_user("Administrator")
        for dt in ("Wedding Payment", "Wedding Need", "Wedding Cost Item", "Wedding Event",
                   "Wedding Category Budget", "Wedding"):
            frappe.db.delete(dt)

    def run_everything(self, user):
        frappe.set_user(user)
        totals = api.wedding_totals()
        self.assertEqual(len(totals), 17)
        api.get_default_wedding()
        for name in CARD_METHODS:
            res = getattr(api, name)()
            if name in TEXT_CARD_METHODS:
                self.assertIsInstance(res, str, name)
                self.assertTrue(res, name)
                continue
            self.assertEqual(set(res), {"value", "fieldtype", "route", "route_options"}, name)
        for report in REPORTS:
            self.assertIsNotNone(run(report, {}), report)
        return totals

    def test_rename_then_delete_all_default_categories(self):
        self.clear_world()
        names = [n for n, _p in install.DEFAULT_CATEGORIES]
        for i, name in enumerate(names):
            frappe.rename_doc("Wedding Category", name, f"ZZ Renamed {i}", force=True)
        self.assertEqual(frappe.db.count("Wedding Category", {"name": ["like", "ZZ Renamed %"]}), 15)
        for i in range(len(names)):
            frappe.delete_doc("Wedding Category", f"ZZ Renamed {i}")
        frappe.delete_doc("Wedding Category", self.category)  # the fixture's own category
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.count("Wedding Category"), 0)

        for user in (ADMIN, M1):  # no category, no wedding
            self.assertIsNone(self.run_everything(user)["wedding"])

        # a wedding with no categories to split, then one new category with data
        frappe.set_user("Administrator")
        wedding = self.make_wedding("ZZ Bare Wedding")
        for user in (ADMIN, M1):
            self.assertEqual(self.run_everything(user)["wedding"], wedding)
        cat = self.make_category("ZZ Only One", 100)
        self.category = cat
        item = self.item(wedding=wedding, status="Booked", agreed_amount=800, estimate=700)
        self.payment(item.name, 300)
        self.need(wedding=wedding)
        for user in (ADMIN, M1):
            totals = self.run_everything(user)
        self.assertEqual((totals["paid"], totals["committed"], totals["balance_to_pay"]), (300, 800, 500))
