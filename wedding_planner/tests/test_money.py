"""Hand-worked tests for wedding_planner.money (plain unittest, no database)."""

import datetime
import re
import unittest
from pathlib import Path

from wedding_planner import money as m

DEFAULT_PERCENTS = [
    ("Venue / Marriage Hall", 14), ("Catering", 23), ("Decoration / Mandap", 7),
    ("Photography and Video", 6), ("Jewellery", 12), ("Clothes", 10),
    ("Makeup and Mehendi", 3), ("Pandit / Priest and Puja Items", 2),
    ("Invitations", 2), ("Music / DJ / Band", 2), ("Transport / Baraat", 2),
    ("Guest Accommodation", 2), ("Return Gifts and Gifts for Relatives", 3),
    ("Honeymoon", 5), ("Miscellaneous / Contingency", 7),
]
TODAY = datetime.date(2026, 12, 1)
TOTAL_KEYS = {
    "wedding", "title", "currency", "wedding_date", "budget", "allocated", "unallocated",
    "estimated", "committed", "paid", "balance_to_pay", "expected_cost", "budget_left",
    "categories_over_budget", "due_in_14_days", "needs_waiting", "days_to_wedding",
}


def item(cat="Hall", est=0, agreed=0, paid=0, status="Idea", due=None):
    return {"category": cat, "estimate": est, "agreed_amount": agreed,
            "paid_amount": paid, "status": status, "balance_due_date": due}


class TestItemRules(unittest.TestCase):
    def test_expected_cost(self):
        self.assertEqual(m.item_expected_cost(100, 150), 150)
        self.assertEqual(m.item_expected_cost(100, 0), 100)
        self.assertEqual(m.item_expected_cost(100, None), 100)
        self.assertEqual(m.item_expected_cost(None, None), 0)
        self.assertEqual(m.item_expected_cost(100, 50), 50)  # lower quote still wins

    def test_payment_state_every_rule(self):
        self.assertEqual(m.item_payment_state(1000, 0), "Unpaid")
        self.assertEqual(m.item_payment_state(0, 0), "Unpaid")
        self.assertEqual(m.item_payment_state(None, None), "Unpaid")
        self.assertEqual(m.item_payment_state(1000, 1001), "Overpaid")
        self.assertEqual(m.item_payment_state(1000, 1000), "Paid")
        self.assertEqual(m.item_payment_state(1000, 400), "Part paid")
        # agreed 0 with money paid is never Paid/Overpaid
        self.assertEqual(m.item_payment_state(0, 500), "Part paid")

    def test_balance(self):
        self.assertEqual(m.item_balance(1000, 400, "Booked"), 600)
        self.assertEqual(m.item_balance(1000, 1500, "Booked"), 0)  # overpaid, never negative
        self.assertEqual(m.item_balance(1000, 400, "Cancelled"), 0)
        self.assertEqual(m.item_balance(0, 0, "Booked"), 0)
        self.assertEqual(m.item_balance(0, 300, "Quoted"), 0)
        self.assertEqual(m.item_balance(100.10, 0.05, "Booked"), 100.05)

    def test_auto_status_every_rule(self):
        # Booked becomes Paid when paid >= agreed > 0
        self.assertEqual(m.item_auto_status("Booked", 1000, 1000), "Paid")
        self.assertEqual(m.item_auto_status("Booked", 1000, 1200), "Paid")
        self.assertEqual(m.item_auto_status("Booked", 1000, 999.99), "Booked")
        self.assertEqual(m.item_auto_status("Booked", 0, 0), "Booked")
        # Paid goes back to Booked when no longer fully paid
        self.assertEqual(m.item_auto_status("Paid", 1500, 1000), "Booked")  # agreed raised
        self.assertEqual(m.item_auto_status("Paid", 1000, 0), "Booked")  # payment removed
        self.assertEqual(m.item_auto_status("Paid", 0, 0), "Booked")
        self.assertEqual(m.item_auto_status("Paid", 1000, 1000), "Paid")
        # other statuses never change, even when fully paid
        for s in ("Idea", "Quoted", "Cancelled"):
            self.assertEqual(m.item_auto_status(s, 1000, 1000), s)
            self.assertEqual(m.item_auto_status(s, 1000, 0), s)

    def test_need_total(self):
        self.assertEqual(m.need_expected_total(3, 1250.5), 3751.5)
        self.assertEqual(m.need_expected_total(0.5, 333.33), 166.67)
        self.assertEqual(m.need_expected_total(None, 100), 0)


class TestSplitBudget(unittest.TestCase):
    def test_default_percents_sum_to_100(self):
        self.assertEqual(sum(p for _c, p in DEFAULT_PERCENTS), 100)
        self.assertEqual(len(DEFAULT_PERCENTS), 15)

    def test_ten_lakh_exact(self):
        rows = m.split_budget(1000000, DEFAULT_PERCENTS)
        self.assertEqual(len(rows), 15)
        self.assertEqual([c for c, _ in rows], [c for c, _ in DEFAULT_PERCENTS])
        self.assertEqual(round(sum(a for _, a in rows) * 100), 100000000)
        self.assertEqual(rows[0][1], 140000)
        self.assertEqual(rows[1][1], 230000)

    def test_rounding_absorbed_by_last_row(self):
        rows = m.split_budget(100, [("a", 33.33), ("b", 33.33), ("c", 33.34)])
        self.assertEqual([a for _, a in rows], [33.33, 33.33, 33.34])
        rows = m.split_budget(100, [("a", 100 / 3), ("b", 100 / 3), ("c", 100 / 3)])
        self.assertEqual(round(sum(a for _, a in rows) * 100), 10000)
        self.assertEqual([a for _, a in rows], [33.33, 33.33, 33.34])
        rows = m.split_budget(0.05, [("a", 50), ("b", 50)])
        self.assertEqual(round(sum(a for _, a in rows) * 100), 5)

    def test_not_100_is_not_absorbed(self):
        rows = m.split_budget(1000, [("a", 30), ("b", 20)])
        self.assertEqual([a for _, a in rows], [300, 200])

    def test_empty_and_zero(self):
        self.assertEqual(m.split_budget(1000, []), [])
        self.assertEqual([a for _, a in m.split_budget(0, DEFAULT_PERCENTS)], [0] * 15)


class TestCategoryRows(unittest.TestCase):
    def setUp(self):
        self.budget = [{"category": "Hall", "allocated": 1000}, {"category": "Food", "allocated": 500}]
        self.items = [
            item("Hall", est=800, agreed=1200, paid=300, status="Booked"),  # over
            item("Hall", est=100, status="Idea"),
            item("Hall", est=9999, agreed=9999, paid=50, status="Cancelled"),  # ignored
            item("Food", est=400, status="Quoted"),
            item("Gifts", est=70, status="Idea"),  # category with no budget row
        ]
        self.rows = {r["category"]: r for r in m.category_rows(self.budget, self.items)}

    def test_hall(self):
        r = self.rows["Hall"]
        self.assertEqual((r["allocated"], r["estimated"], r["committed"], r["paid"]), (1000, 900, 1200, 300))
        self.assertEqual((r["balance_to_pay"], r["expected_cost"], r["over_under"]), (900, 1300, 300))
        self.assertTrue(r["over_budget"])

    def test_within_budget(self):
        r = self.rows["Food"]
        self.assertEqual((r["expected_cost"], r["over_under"], r["over_budget"]), (400, -100, False))
        self.assertEqual(r["committed"], 0)

    def test_no_budget_row_is_not_over_budget(self):
        r = self.rows["Gifts"]
        self.assertEqual((r["allocated"], r["expected_cost"], r["over_under"]), (0, 70, 70))
        self.assertFalse(r["over_budget"])

    def test_budget_row_without_items_and_order(self):
        rows = m.category_rows(self.budget + [{"category": "Music", "allocated": 10}], self.items)
        self.assertEqual([r["category"] for r in rows], ["Hall", "Food", "Music", "Gifts"])
        self.assertEqual(rows[2]["expected_cost"], 0)

    def test_exactly_at_allocation_is_not_over(self):
        r = m.category_rows([{"category": "A", "allocated": 100}], [item("A", est=100)])[0]
        self.assertFalse(r["over_budget"])

    def test_empty(self):
        self.assertEqual(m.category_rows([], []), [])
        self.assertEqual(m.category_rows(None, None), [])


class TestPayerRows(unittest.TestCase):
    def test_grouping(self):
        rows = m.payer_rows([
            {"payer": "Asha", "mode": "UPI", "amount": 100},
            {"payer": "Asha", "mode": "Cash", "amount": 50.5},
            {"payer": "Asha", "mode": "UPI", "amount": 10},
            {"payer": "Ravi", "mode": "Cheque", "amount": 500},
            {"paid_by_name": "Uncle", "mode": "Weird", "amount": 5},
            {"mode": "Cash", "amount": 1},
        ])
        self.assertEqual([r["payer"] for r in rows], ["Ravi", "Asha", "Uncle", "Unknown"])
        asha = rows[1]
        self.assertEqual((asha["count"], asha["UPI"], asha["Cash"], asha["total"]), (3, 110, 50.5, 160.5))
        self.assertEqual(rows[2]["Other"], 5)
        self.assertEqual(m.payer_rows([]), [])


class TestWeddingTotals(unittest.TestCase):
    def test_empty_input_all_zero(self):
        t = m.wedding_totals(None, [], [], 0, TODAY)
        self.assertEqual(set(t), TOTAL_KEYS)
        for k in ("budget", "allocated", "unallocated", "estimated", "committed", "paid",
                  "balance_to_pay", "expected_cost", "budget_left", "categories_over_budget",
                  "due_in_14_days", "needs_waiting"):
            self.assertEqual(t[k], 0, k)
        self.assertIsNone(t["wedding"] or None)
        self.assertIsNone(t["days_to_wedding"])
        self.assertIsNone(t["wedding_date"])
        self.assertEqual(set(m.wedding_totals({}, None, None, None, None)), TOTAL_KEYS)

    def test_worked_example(self):
        wedding = {"name": "W1", "title": "Demo Wedding", "currency": "INR",
                   "total_budget": 5000, "wedding_date": "2027-01-10"}
        budget = [{"category": "Hall", "allocated": 2000}, {"category": "Food", "allocated": 1000}]
        items = [
            item("Hall", est=1500, agreed=2400, paid=1000, status="Booked", due="2026-12-10"),
            item("Food", est=800, agreed=800, paid=800, status="Paid"),
            item("Food", est=300, status="Quoted"),
            item("Gifts", est=200, status="Idea"),
            item("Hall", est=700, agreed=700, paid=200, status="Cancelled", due="2026-12-02"),
        ]
        t = m.wedding_totals(wedding, budget, items, 4, TODAY)
        self.assertEqual(t["wedding"], "W1")
        self.assertEqual(t["budget"], 5000)
        self.assertEqual((t["allocated"], t["unallocated"]), (3000, 2000))
        self.assertEqual(t["estimated"], 2800)       # 1500+800+300+200
        self.assertEqual(t["committed"], 3200)       # 2400+800
        self.assertEqual(t["paid"], 1800)            # 1000+800, cancelled left out
        self.assertEqual(t["balance_to_pay"], 1400)  # Booked hall only
        self.assertEqual(t["expected_cost"], 3700)   # 2400+800+300+200
        self.assertEqual(t["budget_left"], 1300)
        self.assertEqual(t["categories_over_budget"], 2)  # Hall 2400>2000, Food 1100>1000
        self.assertEqual(t["due_in_14_days"], 1400)
        self.assertEqual(t["needs_waiting"], 4)
        self.assertEqual(t["days_to_wedding"], 40)
        self.assertEqual(t["wedding_date"], "2027-01-10")

    def test_due_window_edges(self):
        def due_for(day, **kw):
            it = item(est=100, agreed=100, paid=0, status="Booked", due=day)
            it.update(kw)
            return m.wedding_totals({"total_budget": 1}, [], [it], 0, TODAY)["due_in_14_days"]

        self.assertEqual(due_for(TODAY + datetime.timedelta(days=14)), 100)  # day 14 in
        self.assertEqual(due_for(TODAY + datetime.timedelta(days=15)), 0)    # day 15 out
        self.assertEqual(due_for(TODAY), 100)                                 # today in
        self.assertEqual(due_for(TODAY - datetime.timedelta(days=30)), 100)  # overdue in
        self.assertEqual(due_for(None), 0)                                    # no date
        self.assertEqual(due_for("2026-12-15"), 100)                          # ISO text
        self.assertEqual(due_for("2026-12-16"), 0)
        self.assertEqual(due_for(datetime.datetime(2026, 12, 15, 9, 0)), 100)
        self.assertEqual(due_for(TODAY, paid_amount=100), 0)                         # no balance
        self.assertEqual(due_for(TODAY, status="Cancelled"), 0)
        self.assertEqual(due_for(TODAY, status="Quoted"), 0)

    def test_today_as_text_and_past_wedding(self):
        t = m.wedding_totals({"wedding_date": "2026-11-30"}, [], [], 0, "2026-12-01")
        self.assertEqual(t["days_to_wedding"], -1)

    def test_over_budget_needs_allocation(self):
        t = m.wedding_totals({"total_budget": 100}, [], [item("X", est=500)], 0, TODAY)
        self.assertEqual(t["categories_over_budget"], 0)
        self.assertEqual(t["budget_left"], -400)

    def test_no_wedding_budget_row_for_category(self):
        budget = [{"category": "A", "allocated": 10}]
        t = m.wedding_totals({"total_budget": 10}, budget, [item("B", est=5)], 0, TODAY)
        self.assertEqual(t["expected_cost"], 5)
        self.assertEqual(t["categories_over_budget"], 0)


class TestPurity(unittest.TestCase):
    def test_imports_and_no_db(self):
        src = (Path(m.__file__)).read_text()
        imports = re.findall(r"^\s*(?:from|import)\s+(\S+)(?:\s+import\s+(.+))?", src, re.M)
        frappe_imports = [(a, b) for a, b in imports if a.startswith("frappe")]
        self.assertEqual(frappe_imports, [("frappe.utils", "flt")])
        self.assertNotIn("frappe.db", src)
        self.assertNotIn("frappe.get_", src)
        self.assertNotIn(".sql(", src)


if __name__ == "__main__":
    unittest.main()
