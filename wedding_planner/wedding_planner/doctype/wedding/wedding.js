// Wedding form: totals as indicators (computed by the server in onload), nothing calculated here.
frappe.ui.form.on("Wedding", {
	// A new form opens with one blank category row; drop it so the server can fill the 15 default rows (plan 2.2).
	validate(frm) {
		const rows = frm.doc.category_budgets || [];
		if (frm.is_new() && rows.length && rows.every((r) => !r.category)) frm.clear_table("category_budgets");
	},
	refresh(frm) {
		// Only a Wedding Admin can create a wedding: tell a member instead of showing a dead form.
		if (frm.is_new() && !frappe.model.can_create("Wedding")) {
			frappe.msgprint(__("Only a Wedding Admin can create a wedding."));
			frappe.set_route("List", "Wedding");
			return;
		}
		const t = (frm.doc.__onload || {}).totals;
		if (frm.is_new() || !t) return;
		// whole rupees and no line break inside an amount, so each stat stays on one line
		const money = (v) => format_currency(v, t.currency || frm.doc.currency, 0).replace(/\s/g, "\u00a0");
		frm.dashboard.add_indicator(__("Budget {0}", [money(t.budget)]), "blue");
		frm.dashboard.add_indicator(__("Estimated {0}", [money(t.estimated)]), "blue");
		frm.dashboard.add_indicator(__("Committed {0}", [money(t.committed)]), "orange");
		frm.dashboard.add_indicator(__("Paid {0}", [money(t.paid)]), "green");
		frm.dashboard.add_indicator(
			__("To pay {0}", [money(t.balance_to_pay)]),
			t.balance_to_pay ? "yellow" : "green"
		);
		if (t.budget_left < 0) {
			frm.dashboard.add_indicator(__("Over budget"), "red");
		}
	},
});
