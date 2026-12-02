"""Server rules of plan section 2.6, one test per bullet (ticket T-11).

Run on wptest.localhost only:
    benchl --site wptest.localhost run-tests --module wedding_planner.tests.test_rules
"""

import frappe
from frappe.utils import flt, nowdate

from wedding_planner import api, defaults
from wedding_planner.install import DEFAULT_CATEGORIES
from wedding_planner.tests.utils import ADMIN, M1, M2, WeddingTestCase, tomorrow


def messages():
    return " ".join(str(m) for m in frappe.message_log)


class TestWedding(WeddingTestCase):
    def test_before_insert_fills_currency(self):
        self.assertTrue(self.db("Wedding", self.wedding, "currency") or not frappe.db.get_default("currency"))
        doc = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Cur", "total_budget": 10, "currency": "USD"}).insert()
        self.assertEqual(doc.currency, "USD")

    def test_before_insert_splits_budget_over_active_categories(self):
        frappe.db.delete("Wedding Category Budget")
        frappe.db.delete("Wedding Category")
        a = self.make_category("ZZ Split A", 60)
        b = self.make_category("ZZ Split B", 40)
        self.make_category("ZZ Split Off", 50, active=0)
        doc = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Split", "total_budget": 1000}).insert()
        rows = {r.category: r.allocated for r in doc.category_budgets}
        self.assertEqual(rows, {a: 600, b: 400})
        self.assertEqual((doc.allocated_total, doc.unallocated), (1000, 0))

    def test_before_insert_keeps_rows_given(self):
        doc = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Own", "total_budget": 1000,
                              "category_budgets": [{"category": self.category, "allocated": 5}]}).insert()
        self.assertEqual([(r.category, r.allocated) for r in doc.category_budgets], [(self.category, 5)])

    def test_validate_refuses_duplicate_category_rows(self):
        doc = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Dup", "total_budget": 10,
                              "category_budgets": [{"category": self.category, "allocated": 1},
                                                   {"category": self.category, "allocated": 2}]})
        self.refused(doc.insert)

    def test_validate_refuses_more_than_50_rows(self):
        cats = [self.make_category(f"ZZ Many {i}") for i in range(51)]
        doc = frappe.get_doc({"doctype": "Wedding", "title": "ZZ Many", "total_budget": 10,
                              "category_budgets": [{"category": c, "allocated": 1} for c in cats]})
        self.refused(doc.insert)

    def test_validate_sets_allocated_and_unallocated(self):
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.set("category_budgets", [{"category": self.category, "allocated": 30000}])
        doc.save()
        self.assertEqual((doc.allocated_total, doc.unallocated), (30000, 70000))

    def test_validate_warns_when_allocated_exceeds_budget(self):
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.set("category_budgets", [{"category": self.category, "allocated": 200000}])
        frappe.clear_messages()
        doc.save()
        self.assertIn("more than the total budget", messages())
        self.assertEqual(doc.unallocated, -100000)

    def test_validate_clears_default_when_not_planning(self):
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.is_default = 1
        doc.save()
        self.assertEqual(self.db("Wedding", self.wedding, "is_default"), 1)
        doc.status = "Archived"
        doc.save()
        self.assertEqual(self.db("Wedding", self.wedding, "is_default"), 0)

    def test_on_update_unticks_other_default(self):
        other = self.make_wedding("ZZ Other", is_default=1)
        self.assertEqual(self.db("Wedding", other, "is_default"), 1)
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.is_default = 1
        doc.save()
        self.assertEqual(self.db("Wedding", other, "is_default"), 0)
        self.assertEqual(self.db("Wedding", self.wedding, "is_default"), 1)

    def test_on_update_syncs_global_default(self):
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.is_default = 1
        doc.save()
        self.assertEqual(frappe.defaults.get_global_default("wedding"), self.wedding)

    def test_on_trash_refuses_with_children(self):
        item = self.item()
        frappe.set_user("Administrator")
        with self.assertRaisesRegex(frappe.ValidationError, "Set the status to Archived instead"):
            frappe.delete_doc("Wedding", self.wedding)
        frappe.delete_doc("Wedding Cost Item", item.name)
        frappe.get_doc({"doctype": "Wedding Event", "event_name": "ZZ Event", "wedding": self.wedding}).insert()
        with self.assertRaisesRegex(frappe.ValidationError, "Archived"):
            frappe.delete_doc("Wedding", self.wedding)

    def test_on_trash_refuses_with_need_or_payment(self):
        self.need(user=ADMIN)
        frappe.set_user("Administrator")
        with self.assertRaisesRegex(frappe.ValidationError, "Archived"):
            frappe.delete_doc("Wedding", self.wedding)

    def test_after_delete_syncs_default(self):
        frappe.db.delete("Wedding")
        frappe.defaults.set_global_default("wedding", "ZZ gone")
        name = self.make_wedding("ZZ Last")
        self.assertEqual(frappe.defaults.get_global_default("wedding"), name)
        frappe.delete_doc("Wedding", name)
        self.assertFalse(frappe.defaults.get_global_default("wedding"))

    def test_after_rename_syncs_default(self):
        frappe.db.delete("Wedding")
        name = self.make_wedding("ZZ Before")
        new = frappe.rename_doc("Wedding", name, "ZZ After Rename", force=True)
        self.assertEqual(frappe.defaults.get_global_default("wedding"), new)

    def test_onload_has_totals(self):
        self.item(estimate=700)
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding", self.wedding)
        doc.run_method("onload")
        totals = doc.get_onload("totals")
        self.assertEqual(totals["estimated"], 700)
        self.assertEqual(totals["budget"], 100000)

    def test_default_wedding_p17(self):
        frappe.db.delete("Wedding")
        self.assertIsNone(defaults.get_default_wedding_name())
        a = self.make_wedding("ZZ P17 A")
        self.assertEqual(defaults.get_default_wedding_name(), a)
        b = self.make_wedding("ZZ P17 B")
        self.assertEqual(defaults.get_default_wedding_name(), b)  # newest Planning
        frappe.db.set_value("Wedding", a, "is_default", 1)
        self.assertEqual(defaults.get_default_wedding_name(), a)  # ticked wins
        frappe.db.set_value("Wedding", {"name": ["in", [a, b]]}, "status", "Archived")
        self.assertIsNone(defaults.get_default_wedding_name())
        frappe.db.set_value("Wedding", b, "status", "Completed")
        self.assertEqual(defaults.get_default_wedding_name(), b)


class TestCategoryAndEvent(WeddingTestCase):
    def test_category_percent_bounds(self):
        for bad in (-1, 101):
            self.refused(lambda bad=bad: self.make_category(f"ZZ Bad {bad}", bad))

    def test_category_in_use_cannot_be_deleted(self):
        self.item()
        frappe.set_user("Administrator")
        with self.assertRaisesRegex(frappe.ValidationError, "in use"):
            frappe.delete_doc("Wedding Category", self.category)

    def test_event_without_wedding_gets_default(self):
        frappe.set_user("Administrator")
        ev = frappe.get_doc({"doctype": "Wedding Event", "event_name": "ZZ Ev"}).insert()
        self.assertEqual(ev.wedding, defaults.get_default_wedding_name())


class TestCostItem(WeddingTestCase):
    def test_wedding_filled_from_default(self):
        frappe.set_user(M1)
        doc = frappe.get_doc({"doctype": "Wedding Cost Item", "title": "ZZ no wedding",
                              "category": self.category, "estimate": 5}).insert()
        self.assertEqual(doc.wedding, defaults.get_default_wedding_name())

    def test_no_wedding_at_all_is_refused(self):
        frappe.db.delete("Wedding")
        frappe.set_user(M1)
        doc = frappe.get_doc({"doctype": "Wedding Cost Item", "title": "ZZ none", "category": self.category})
        with self.assertRaisesRegex(frappe.ValidationError, "Create a wedding first"):
            doc.insert()

    def test_new_item_on_archived_wedding_refused(self):
        frappe.db.set_value("Wedding", self.wedding, "status", "Archived")
        self.refused(self.item)

    def test_inactive_category_refused_when_new_or_changed(self):
        off = self.make_category("ZZ Off", active=0)
        self.refused(lambda: self.item(category=off))
        doc = self.item()
        doc.category = off
        self.refused(doc.save)
        # an item already on a category that is later deactivated can still be saved
        frappe.db.set_value("Wedding Category", self.category, "is_active", 0)
        doc = frappe.get_doc("Wedding Cost Item", doc.name)
        doc.category = self.category
        doc.notes = "still saves"
        doc.save()

    def test_event_must_belong_to_same_wedding(self):
        other = self.make_wedding("ZZ Other W")
        ev = frappe.get_doc({"doctype": "Wedding Event", "event_name": "ZZ Ev", "wedding": other}).insert().name
        self.refused(lambda: self.item(event=ev))

    def test_computed_fields(self):
        doc = self.item(estimate=1000, agreed_amount=1500, status="Quoted")
        self.assertEqual((doc.expected_cost, doc.balance, doc.paid_amount), (1500, 1500, 0))
        self.assertEqual(doc.payment_state, "Unpaid")
        self.assertEqual(self.item(estimate=800).expected_cost, 800)

    def test_booked_needs_agreed_amount(self):
        with self.assertRaisesRegex(frappe.ValidationError, "Enter the agreed amount"):
            self.item(status="Booked")
        self.assertEqual(self.item(status="Booked", agreed_amount=10).status, "Booked")

    def test_paid_cannot_be_set_by_hand(self):
        with self.assertRaisesRegex(frappe.ValidationError, "Paid is set automatically"):
            self.item(status="Paid", agreed_amount=500)
        doc = self.item(status="Booked", agreed_amount=500)
        doc.status = "Paid"
        with self.assertRaisesRegex(frappe.ValidationError, "Paid is set automatically"):
            doc.save()

    def test_paid_item_goes_back_to_booked_when_agreed_raised(self):
        doc = self.item(status="Booked", agreed_amount=500)
        self.payment(doc.name, 500)
        self.assertEqual(self.db("Wedding Cost Item", doc.name, "status"), "Paid")
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Cost Item", doc.name)
        doc.agreed_amount = 800
        doc.save()
        self.assertEqual(doc.status, "Booked")
        self.assertEqual(doc.balance, 300)

    def test_booked_fully_paid_becomes_paid_on_save(self):
        doc = self.item(status="Booked", agreed_amount=500)
        self.payment(doc.name, 500)
        frappe.db.set_value("Wedding Cost Item", doc.name, "status", "Booked")
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Cost Item", doc.name)
        doc.save()
        self.assertEqual((doc.status, doc.payment_state), ("Paid", "Paid"))

    def test_cancel_with_payments_warns(self):
        doc = self.item(status="Booked", agreed_amount=500)
        self.payment(doc.name, 100)
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Cost Item", doc.name)
        doc.status = "Cancelled"
        frappe.clear_messages()
        doc.save()
        self.assertIn("no longer count in Paid", messages())
        self.assertEqual(doc.balance, 0)

    def test_over_budget_message(self):
        w = frappe.get_doc("Wedding", self.wedding)
        w.set("category_budgets", [{"category": self.category, "allocated": 1000}])
        w.save()
        frappe.clear_messages()
        self.item(estimate=5000)
        self.assertIn("over its budget", messages())

    def test_on_trash_refused_with_payments(self):
        doc = self.item(status="Booked", agreed_amount=500)
        self.payment(doc.name, 100)
        frappe.set_user("Administrator")
        with self.assertRaisesRegex(frappe.ValidationError, "has payments. Set it to Cancelled"):
            frappe.delete_doc("Wedding Cost Item", doc.name)
        # without payments it can go
        free = self.item(title="ZZ free")
        frappe.set_user("Administrator")
        frappe.delete_doc("Wedding Cost Item", free.name)
        self.assertFalse(frappe.db.exists("Wedding Cost Item", free.name))


class TestPayment(WeddingTestCase):
    def setUp(self):
        super().setUp()
        self.booked = self.item(status="Booked", agreed_amount=1000, balance_due_date=tomorrow())

    def test_amount_must_be_positive(self):
        for bad in (0, -5):
            self.refused(lambda bad=bad: self.payment(self.booked.name, bad))

    def test_date_not_in_future(self):
        with self.assertRaisesRegex(frappe.ValidationError, "cannot be in the future"):
            self.payment(self.booked.name, 10, payment_date=tomorrow())

    def test_item_not_cancelled(self):
        frappe.set_user(ADMIN)
        frappe.db.set_value("Wedding Cost Item", self.booked.name, "status", "Cancelled")
        with self.assertRaisesRegex(frappe.ValidationError, "You cannot add a payment to it"):
            self.payment(self.booked.name, 10)

    def test_cancelled_item_existing_payment_still_editable(self):
        pay = self.payment(self.booked.name, 10)
        frappe.db.set_value("Wedding Cost Item", self.booked.name, "status", "Cancelled")
        pay = frappe.get_doc("Wedding Payment", pay.name)
        pay.note = "edit after cancel"
        pay.save()

    def test_wedding_follows_item(self):
        other = self.make_wedding("ZZ Other W2")
        pay = self.payment(self.booked.name, 10, wedding=other)
        self.assertEqual(pay.wedding, self.wedding)

    def test_payer_rule(self):
        # Frappe refills paid_by_user with the session user on insert, so the "nobody" branch
        # is exercised on the controller method directly
        frappe.set_user(ADMIN)
        doc = frappe.get_doc({"doctype": "Wedding Payment", "cost_item": self.booked.name, "amount": 10,
                              "payment_date": nowdate(), "mode": "Cash"})
        doc.paid_by_user = None
        with self.assertRaisesRegex(frappe.ValidationError, "Say who paid"):
            doc._set_payer()
        pay = self.payment(self.booked.name, 10, paid_by_name="  ZZ Uncle ", paid_by_user=M1)
        self.assertEqual((pay.payer, pay.paid_by_user), ("ZZ Uncle", None))
        pay = self.payment(self.booked.name, 10, paid_by_name=None, paid_by_user=M2)
        self.assertEqual(pay.payer, frappe.utils.get_fullname(M2))
        self.assertEqual(pay.paid_by_user, M2)

    def test_receipt_must_be_private(self):
        with self.assertRaisesRegex(frappe.ValidationError, "receipt as a private file"):
            self.payment(self.booked.name, 10, receipt="/files/x.pdf")
        self.payment(self.booked.name, 10, receipt="/private/files/x.pdf")

    def test_overpaid_warning(self):
        self.payment(self.booked.name, 900)
        frappe.clear_messages()
        self.payment(self.booked.name, 200)
        self.assertIn("more than the agreed amount", messages())
        self.assertEqual(self.db("Wedding Cost Item", self.booked.name, "payment_state"), "Overpaid")

    def test_on_update_and_after_delete_recompute_item(self):
        p1 = self.payment(self.booked.name, 400)
        self.payment(self.booked.name, 600, user=M2)
        row = frappe.db.get_value("Wedding Cost Item", self.booked.name,
                                  ["paid_amount", "balance", "payment_state", "status"], as_dict=True)
        self.assertEqual((row.paid_amount, row.balance, row.payment_state, row.status), (1000, 0, "Paid", "Paid"))
        frappe.set_user("Administrator")
        frappe.delete_doc("Wedding Payment", p1.name)
        row = frappe.db.get_value("Wedding Cost Item", self.booked.name,
                                  ["paid_amount", "balance", "payment_state", "status"], as_dict=True)
        self.assertEqual((row.paid_amount, row.balance, row.payment_state, row.status), (600, 400, "Part paid", "Booked"))

    def test_recompute_does_not_touch_modified(self):
        before = self.db("Wedding Cost Item", self.booked.name, "modified")
        self.payment(self.booked.name, 100)
        self.assertEqual(self.db("Wedding Cost Item", self.booked.name, "modified"), before)

    def test_recompute_twice_is_safe(self):
        from wedding_planner import payments
        self.payment(self.booked.name, 100)
        payments.recompute_item(self.booked.name)
        payments.recompute_item(self.booked.name)
        self.assertEqual(self.db("Wedding Cost Item", self.booked.name, "paid_amount"), 100)

    def test_private_files_only(self):
        from wedding_planner.files import refuse_public
        pub = frappe._dict(attached_to_doctype="Wedding Cost Item", is_private=0)
        with self.assertRaisesRegex(frappe.ValidationError, "must be private"):
            refuse_public(pub)
        refuse_public(frappe._dict(attached_to_doctype="Wedding Cost Item", is_private=1))
        refuse_public(frappe._dict(attached_to_doctype="ToDo", is_private=0))
        doc = frappe.get_doc({"doctype": "File", "file_name": "zz.txt", "content": "x", "is_private": 0,
                              "attached_to_doctype": "Wedding Cost Item", "attached_to_name": self.booked.name})
        with self.assertRaisesRegex(frappe.ValidationError, "must be private"):
            doc.insert()


class TestNeed(WeddingTestCase):
    def test_wedding_filled_and_total(self):
        frappe.set_user(M1)
        need = frappe.get_doc({"doctype": "Wedding Need", "item_name": "ZZ n", "category": self.category,
                               "quantity": 3, "expected_each": 250}).insert()
        self.assertEqual(need.wedding, defaults.get_default_wedding_name())
        self.assertEqual(need.expected_total, 750)

    def test_owner_can_mark_bought_from_form_style_dict(self):
        need = self.need(quantity=150, expected_each=120)
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Approved"
        doc.save()
        self.assertEqual(doc.decided_by_name, frappe.utils.get_fullname(ADMIN))
        frappe.set_user(M1)
        # what the Desk form posts: whole numbers as ints, notes changed, status moved on
        form = frappe.get_doc("Wedding Need", need.name).as_dict()
        form.update({"quantity": 150, "expected_each": 120, "notes": "bought it", "status": "Bought"})
        frappe.get_doc(form).save()
        self.assertEqual(self.db("Wedding Need", need.name, "status"), "Bought")
        # but the amounts stay locked
        frappe.set_user(M1)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.expected_each = 121
        with self.assertRaisesRegex(frappe.ValidationError, "decided"):
            doc.save()

    def test_caps(self):
        self.refused(lambda: self.need(quantity=1000000, expected_each=10000000000))
        frappe.set_user(ADMIN)
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc({"doctype": "Wedding Event", "event_name": "ZZ e", "venue_note": "x" * 2001}).insert()

    def test_quantity_must_be_positive(self):
        for bad in (0, -1, 2e6):
            self.refused(lambda bad=bad: self.need(quantity=bad))

    def test_member_new_need_must_be_requested(self):
        self.refused(lambda: self.need(status="Approved"))
        self.assertEqual(self.need().status, "Requested")
        self.assertEqual(self.need(user=ADMIN, status="Approved").status, "Approved")

    def test_member_cannot_approve_or_reject(self):
        need = self.need()
        for status in ("Approved", "Rejected"):
            frappe.set_user(M1)
            doc = frappe.get_doc("Wedding Need", need.name)
            doc.status = status
            with self.assertRaisesRegex(frappe.ValidationError, "Only a Wedding Admin"):
                doc.save()

    def test_admin_decides_own_need_and_sets_decided_by(self):
        need = self.need(user=ADMIN)
        frappe.set_user(ADMIN)
        need.status = "Approved"
        need.save()
        self.assertEqual(need.decided_by, ADMIN)
        self.assertTrue(need.decided_on)
        need.status = "Rejected"
        need.save()
        self.assertEqual(need.decided_by, ADMIN)

    def test_set_back_to_requested_clears_decision(self):
        need = self.need()
        frappe.set_user(ADMIN)
        need = frappe.get_doc("Wedding Need", need.name)
        need.status = "Approved"
        need.save()
        need.status = "Requested"
        need.save()
        self.assertFalse(need.decided_by)
        self.assertFalse(need.decided_on)

    def test_approved_to_bought_owner_or_admin_only(self):
        need = self.need(user=M1)
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Approved"
        doc.save()
        frappe.set_user(M2)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Bought"
        # a member who is not the owner cannot even save the need (DocPerm if_owner), so the
        # owner-or-admin rule is reached by the owner and by an admin
        self.denied(doc.save)
        frappe.set_user(ADMIN)
        admin_doc = frappe.get_doc("Wedding Need", need.name)
        self.assertEqual(admin_doc.status, "Approved")
        frappe.set_user(M1)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Bought"
        doc.save()
        self.assertEqual(self.db("Wedding Need", need.name, "status"), "Bought")

    def test_other_status_changes_are_admin_only(self):
        need = self.need()
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Rejected"
        doc.save()
        for status in ("Approved", "Requested"):
            frappe.set_user(M1)
            doc = frappe.get_doc("Wedding Need", need.name)
            doc.status = status
            with self.assertRaisesRegex(frappe.ValidationError, "Only a Wedding Admin"):
                doc.save()
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Approved"
        doc.save()
        self.assertEqual(doc.status, "Approved")

    def test_decided_need_member_edits_limited(self):
        need = self.need()
        frappe.set_user(ADMIN)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.status = "Approved"
        doc.save()
        frappe.set_user(M1)
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.quantity = 9
        with self.assertRaisesRegex(frappe.ValidationError, "has been decided"):
            doc.save()
        doc = frappe.get_doc("Wedding Need", need.name)
        doc.notes = "fine"
        doc.save()
        # while Requested the owner may edit the open fields
        open_need = self.need()
        open_need.quantity = 5
        open_need.save()
        self.assertEqual(open_need.expected_total, 2500)

    def test_delete_rules(self):
        mine = self.need(user=M1)
        frappe.set_user(M2)
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            frappe.delete_doc("Wedding Need", mine.name)
        frappe.set_user(M1)
        frappe.delete_doc("Wedding Need", mine.name)
        self.assertFalse(frappe.db.exists("Wedding Need", mine.name))
        decided = self.need(user=M1)
        frappe.set_user(ADMIN)
        decided.status = "Approved"
        decided.save()
        frappe.set_user(M1)
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            frappe.delete_doc("Wedding Need", decided.name)
        self.assertTrue(frappe.db.exists("Wedding Need", decided.name))

    def test_need_with_cost_item_deleted_by_admin_only(self):
        need = self.need(user=ADMIN)
        frappe.set_user(ADMIN)
        need.status = "Approved"
        need.save()
        frappe.set_user(ADMIN)
        res = api.create_cost_item_from_need(need.name)
        self.assertEqual(self.db("Wedding Need", need.name, "cost_item"), res["cost_item"])
        self.assertEqual(flt(self.db("Wedding Cost Item", res["cost_item"], "estimate")), 1000)
        frappe.set_user(M1)
        frappe.db.set_value("Wedding Need", need.name, "owner", M1)
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            frappe.delete_doc("Wedding Need", need.name)
        self.assertTrue(frappe.db.exists("Wedding Need", need.name))
        frappe.set_user(ADMIN)
        frappe.delete_doc("Wedding Need", need.name)
