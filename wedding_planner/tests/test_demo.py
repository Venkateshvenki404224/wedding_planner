"""Tests for the demo data table, loader, remover and reset (plan section 6, ticket T-10).

Run on wptest.localhost only (never on the demo site):
    benchl --site wptest.localhost run-tests --module wedding_planner.tests.test_demo

TestDemoTable is pure (no database). TestDemoLoader needs the site. The tests call no
commit; every test runs inside a savepoint that is rolled back.
"""

import re
import time
import unittest

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, nowdate

from wedding_planner.demo import data, loader
from wedding_planner.install import DEFAULT_CATEGORIES

REAL_TITLE = "Test Real Wedding"


class TestDemoTable(unittest.TestCase):
    """The table in data.py against its own EXPECTED dict, summed independently."""

    def test_item_counts_and_statuses(self):
        self.assertEqual(len(data.ITEMS), 60)
        self.assertEqual([r[0] for r in data.ITEMS], list(range(1, 61)))
        counts = {}
        for r in data.ITEMS:
            counts[r[3]] = counts.get(r[3], 0) + 1
        self.assertEqual(counts, data.STATUS_COUNTS_ITEMS)
        self.assertEqual(sorted({r[2] for r in data.ITEMS}), list(range(15)))

    def test_rows_follow_the_rules(self):
        for no, title, cat, status, est, agreed, due, paid, n, need in data.ITEMS:
            if status in ("Booked", "Paid"):
                self.assertGreater(agreed, 0, title)
            else:
                self.assertEqual(agreed, 0, title)
            if status == "Paid":
                self.assertGreaterEqual(paid, agreed, title)
            if status in ("Idea", "Quoted", "Cancelled"):
                self.assertEqual(paid, 0, title)
            self.assertEqual(bool(n), bool(paid), title)

    def test_payments(self):
        plan = data.payment_plan()
        self.assertEqual(len(plan), data.EXPECTED_COUNTS["payments"])
        self.assertTrue(75 >= max(p["days_ago"] for p in plan))
        self.assertTrue(1 <= min(p["days_ago"] for p in plan))
        self.assertEqual({p["mode"] for p in plan}, set(data.PAYMENT_MODES))
        cash = [p for p in plan if p["mode"] == "Cash" and not p["reference"]]
        self.assertGreaterEqual(len(cash), 10)
        self.assertEqual({p["payer_name"] for p in plan}, set(data.PAYER_NAMES))
        paid_by_item = {}
        for p in plan:
            self.assertGreater(p["amount"], 0)
            paid_by_item[p["item_no"]] = paid_by_item.get(p["item_no"], 0) + p["amount"]
        for r in data.ITEMS:
            self.assertEqual(paid_by_item.get(r[0], 0), r[7], r[1])

    def test_dates_overdue_and_soon(self):
        booked = [r for r in data.ITEMS if r[3] == "Booked"]
        overdue = [r for r in booked if r[6] is not None and r[6] < 0]
        soon = [r for r in booked if r[6] is not None and 0 <= r[6] <= 14]
        self.assertEqual(len(overdue), 2)
        self.assertEqual(len(soon), 4)
        self.assertEqual(sorted(r[6] for r in overdue), [-10, -3])
        self.assertEqual(sorted(r[6] for r in soon), [3, 5, 9, 13])
        for r in overdue + soon:  # they must really owe something
            paid = r[7]
            self.assertGreater(r[5] - paid, 0, r[1])

    def test_part_and_overpaid(self):
        part = [r for r in data.ITEMS if r[3] == "Booked" and r[7] > 0]
        self.assertEqual(len(part), data.EXPECTED_COUNTS["part_paid_items"])
        over = [r for r in data.ITEMS if r[3] == "Paid" and r[7] > r[5]]
        self.assertEqual(len(over), 1)

    def test_needs(self):
        self.assertEqual(len(data.NEEDS), 15)
        counts = {}
        for n in data.NEEDS:
            counts[n[4]] = counts.get(n[4], 0) + 1
        self.assertEqual(counts, {"Requested": 5, "Approved": 3, "Approved item": 3,
                                  "Rejected": 2, "Bought": 2})
        # The cost items made from needs match their need.
        for r in data.ITEMS:
            if r[9] is not None:
                need = data.NEEDS[r[9]]
                self.assertEqual(need[4], "Approved item")
                self.assertEqual((r[1], r[2], r[3], r[4]), (need[0], need[1], "Idea", need[2] * need[3]))

    def test_expected_totals_by_independent_sum(self):
        percents = [p for _n, p in DEFAULT_CATEGORIES]
        allocated = {c: data.TOTAL_BUDGET * p / 100 for c, p in enumerate(percents)}
        live = [r for r in data.ITEMS if r[3] != "Cancelled"]
        expected_cost = {}
        for r in live:
            expected_cost[r[2]] = expected_cost.get(r[2], 0) + (r[5] or r[4])
        booked = [r for r in data.ITEMS if r[3] == "Booked"]
        paid_items = [r for r in data.ITEMS if r[3] == "Paid"]
        exp = data.EXPECTED
        self.assertEqual(exp["budget"], data.TOTAL_BUDGET)
        self.assertEqual(sum(allocated.values()), exp["allocated"])
        self.assertEqual(sum(r[4] for r in live), exp["estimated"])
        self.assertEqual(sum(r[5] for r in booked + paid_items), exp["committed"])
        self.assertEqual(sum(r[7] for r in live), exp["paid"])
        self.assertEqual(sum(r[5] - r[7] for r in booked), exp["balance_to_pay"])
        self.assertEqual(sum(expected_cost.values()), exp["expected_cost"])
        self.assertEqual(exp["budget"] - exp["expected_cost"], exp["budget_left"])
        over = [c for c, v in expected_cost.items() if v > allocated[c]]
        self.assertEqual(sorted(over), [1, 5])  # Catering and Clothes
        self.assertEqual(len(over), exp["categories_over_budget"])
        due = sum(r[5] - r[7] for r in booked if r[6] is not None and r[6] <= 14 and r[5] - r[7] > 0)
        self.assertEqual(due, exp["due_in_14_days"])
        self.assertEqual(exp["needs_waiting"], 5)
        self.assertEqual(exp["days_to_wedding"], data.WEDDING_DAYS_AHEAD)

    def test_names_are_invented(self):
        text = open(data.__file__).read().lower()
        words = re.findall(r"[a-z]+", text)
        forbidden = ["taj", "oberoi", "reliance", "tanishq", "kalyan", "sabyasachi", "manyavar",
                     "temple", "mosque", "church", "gurdwara", "mandir", "masjid", "gmail",
                     "yahoo", "facebook", "instagram", "whatsapp", "selfmade", "ninja", "sna"]
        for word in forbidden:
            self.assertNotIn(word, words)
        for vendor in data.VENDOR_OF_CAT.values():
            self.assertTrue(vendor is None or vendor.startswith(("Sample ", "Demo ")), vendor)
        for name in data.PAYER_NAMES:
            self.assertTrue(name is None or name.startswith("Demo "), name)
        self.assertNotRegex(text, r"\+91 [1-9]|\b[6-9]\d{9}\b")  # no realistic phone number


class TestDemoLoader(IntegrationTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        frappe.db.savepoint("t_demo")
        for name, percent in DEFAULT_CATEGORIES:
            if not frappe.db.exists("Wedding Category", name):
                frappe.get_doc({"doctype": "Wedding Category", "category_name": name,
                                "default_percent": percent, "is_active": 1}).insert()
        self.assertEqual(frappe.db.count("Wedding"), 0, "wptest must hold no wedding before a test")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="t_demo")

    # helpers
    def counts(self, **flt):
        return {d: frappe.db.count(d, flt) for d in
                ("Wedding", "Wedding Event", "Wedding Cost Item", "Wedding Payment", "Wedding Need")}

    def real_wedding(self):
        return frappe.get_doc({"doctype": "Wedding", "title": REAL_TITLE, "total_budget": 500000}).insert()

    def real_item(self, wedding, title="Real test item"):
        category = frappe.get_all("Wedding Category", fields=["name"], limit=1)[0].name
        return frappe.get_doc({"doctype": "Wedding Cost Item", "wedding": wedding, "title": title,
                               "category": category, "estimate": 1000}).insert()

    def test_load_counts_and_speed(self):
        start = time.monotonic()
        result = loader.load()
        seconds = time.monotonic() - start
        print("\ndemo load: %.1f s" % seconds)
        self.assertLessEqual(seconds, 30)
        self.assertEqual(result["wedding"], data.DEMO_TITLE)
        self.assertEqual(result["events"], 4)
        self.assertEqual(result["items"], 60)
        self.assertEqual(result["needs"], 15)
        self.assertEqual(result["payments"], data.EXPECTED_COUNTS["payments"])
        self.assertEqual(self.counts(), {"Wedding": 1, "Wedding Event": 4, "Wedding Cost Item": 60,
                                         "Wedding Payment": 81, "Wedding Need": 15})
        self.assertEqual(self.counts(is_demo=1), self.counts())
        wedding = frappe.get_doc("Wedding", data.DEMO_TITLE)
        self.assertEqual(wedding.total_budget, data.TOTAL_BUDGET)
        self.assertEqual(str(wedding.wedding_date), str(add_days(nowdate(), 90)))
        self.assertEqual(len(wedding.category_budgets), 15)
        # statuses that do not depend on the final item rules
        by = {s: frappe.db.count("Wedding Cost Item", {"status": s}) for s in
              ("Idea", "Quoted", "Booked", "Paid", "Cancelled")}
        self.assertEqual((by["Idea"], by["Quoted"], by["Cancelled"]), (12, 10, 4))
        self.assertEqual(by["Booked"] + by["Paid"], 34)

    def test_second_load_refused_and_creates_nothing(self):
        loader.load()
        before = self.counts()
        with self.assertRaises(frappe.ValidationError) as ctx:
            loader.load()
        self.assertIn("already loaded", str(ctx.exception))
        self.assertEqual(self.counts(), before)

    def test_load_refused_when_a_wedding_has_the_demo_title(self):
        frappe.get_doc({"doctype": "Wedding", "title": data.DEMO_TITLE, "total_budget": 1000}).insert()
        with self.assertRaises(frappe.ValidationError) as ctx:
            loader.load()
        self.assertIn(data.DEMO_TITLE, str(ctx.exception))
        self.assertIn("already exists", str(ctx.exception))
        self.assertEqual(frappe.db.count("Wedding Cost Item"), 0)

    def test_overdue_and_due_soon_on_any_date(self):
        loader.load()
        today = getdate(nowdate())
        booked = frappe.get_all("Wedding Cost Item", filters={"status": "Booked"},
                                fields=["balance_due_date", "balance"])
        overdue = [r for r in booked if r.balance_due_date and r.balance_due_date < today]
        soon = [r for r in booked if r.balance_due_date and today <= r.balance_due_date <= add_days(today, 14)]
        self.assertEqual(len(overdue), 2)
        self.assertEqual(len(soon), 4)

    def test_remove_keeps_real_data_and_categories(self):
        loader.load()
        real = self.real_wedding()
        real_item = self.real_item(real.name)
        categories = frappe.db.count("Wedding Category")
        result = loader.remove()
        self.assertEqual(result["kept"], [])
        self.assertEqual(result["deleted"], {"payments": 81, "needs": 15, "items": 60,
                                             "events": 4, "weddings": 1})
        self.assertEqual(frappe.db.count("Wedding", {"is_demo": 1}), 0)
        for d in ("Wedding Event", "Wedding Payment", "Wedding Need"):
            self.assertEqual(frappe.db.count(d), 0)
        self.assertEqual(frappe.db.count("Wedding Cost Item"), 1)
        self.assertTrue(frappe.db.exists("Wedding", real.name))
        self.assertTrue(frappe.db.exists("Wedding Cost Item", real_item.name))
        self.assertEqual(frappe.db.count("Wedding Category"), categories)
        self.assertGreaterEqual(categories, 15)

    def test_remove_keeps_demo_wedding_with_a_real_item(self):
        loader.load()
        real_item = self.real_item(data.DEMO_TITLE)
        result = loader.remove()
        self.assertEqual(result["kept"], [data.DEMO_TITLE])
        self.assertEqual(result["deleted"]["weddings"], 0)
        self.assertEqual(frappe.db.get_value("Wedding", data.DEMO_TITLE, "is_demo"), 0)
        self.assertTrue(frappe.db.exists("Wedding Cost Item", real_item.name))
        self.assertEqual(frappe.db.count("Wedding Cost Item"), 1)
        # load is refused with a message that names the kept wedding, no duplicate-name error
        with self.assertRaises(frappe.ValidationError) as ctx:
            loader.load()
        self.assertIn(data.DEMO_TITLE, str(ctx.exception))
        self.assertNotIn("Duplicate", str(ctx.exception))

    def test_reset_purges_records_that_are_not_demo(self):
        loader.load()
        item = frappe.get_all("Wedding Cost Item", filters={"status": ["in", ["Booked", "Idea"]]},
                              fields=["name"], limit=1)[0].name
        category = frappe.get_all("Wedding Category", fields=["name"], limit=1)[0].name
        frappe.get_doc({"doctype": "Wedding Need", "wedding": data.DEMO_TITLE, "item_name": "Added need",
                        "category": category, "quantity": 1, "expected_each": 100}).insert()
        for n in range(2):
            self.real_item(data.DEMO_TITLE, "Added item %d" % n)
        for n in range(2):
            frappe.get_doc({"doctype": "Wedding Payment", "cost_item": item, "amount": 100 + n,
                            "payment_date": nowdate(), "mode": "Cash",
                            "paid_by_name": "Demo Parent"}).insert()
        result = loader.reset()
        self.assertEqual(result["deleted"]["payments"], 83)
        self.assertEqual(result["deleted"]["items"], 62)
        self.assertEqual(result["deleted"]["needs"], 16)
        self.assertEqual(self.counts(), {"Wedding": 1, "Wedding Event": 4, "Wedding Cost Item": 60,
                                         "Wedding Payment": 81, "Wedding Need": 15})
        self.assertEqual(self.counts(is_demo=1), self.counts())

    def test_member_cannot_call_the_demo_methods(self):
        from wedding_planner import api

        email = "tmp.demo.member@example.com"
        if not frappe.db.exists("User", email):
            frappe.get_doc({"doctype": "User", "email": email, "first_name": "Tmp", "send_welcome_email": 0,
                            "roles": [{"role": "Wedding Member"}]}).insert()
        frappe.set_user(email)
        for method in (api.load_demo_data, api.remove_demo_data):
            with self.assertRaises(frappe.PermissionError):
                method()
        frappe.set_user("Administrator")
        self.assertEqual(self.counts()["Wedding"], 0)

    def test_need_with_cost_item_can_still_be_saved(self):
        """create_cost_item_from_need must release its document lock (a stale lock blocks every later save)."""
        loader.load()
        need = frappe.get_all("Wedding Need", filters={"cost_item": ["is", "set"]}, fields=["name"], limit=1)[0].name
        doc = frappe.get_doc("Wedding Need", need)
        doc.notes = "saved again"
        doc.save()
