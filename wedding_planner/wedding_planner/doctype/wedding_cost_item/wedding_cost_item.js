// Money fields show no currency sign while editable (Frappe shows it only on read only fields): put it in the label.
frappe.provide("wedding_planner");
wedding_planner.sign_label = function (field) {
	const c = frappe.boot.sysdefaults && frappe.boot.sysdefaults.currency;
	if (!field || !c || field.df.label.endsWith(")")) return;
	field.df.label = `${field.df.label} (${get_currency_symbol(c) || c})`;
	field.refresh();
};

// Cost Item form: payment-state indicator and the "Add Payment" quick entry.
frappe.ui.form.on("Wedding Cost Item", {
	refresh(frm) {
		wedding_planner.sign_label(frm.fields_dict.estimate);
		wedding_planner.sign_label(frm.fields_dict.agreed_amount);
		if (frm.is_new()) return;
		const state = {
			Overpaid: ["Overpaid", "red"],
			"Part paid": ["Part paid", "orange"],
		}[frm.doc.payment_state];
		if (frm.doc.status === "Cancelled") frm.page.set_indicator(__("Cancelled"), "gray");
		else if (frm.doc.status === "Paid" && frm.doc.payment_state !== "Overpaid")
			frm.page.set_indicator(__("Paid"), "green");
		else if (state) frm.page.set_indicator(__(state[0]), state[1]);
		else frm.page.set_indicator(__(frm.doc.status), "blue");

		if (frm.doc.status !== "Cancelled" && !frm.is_dirty()) {
			const add_payment = () => {
				// the full Payment form: the item picker, the sign and the mode label live there
				frappe.new_doc("Wedding Payment", { cost_item: frm.doc.name });
			};
			if (frappe.is_mobile()) frm.page.set_primary_action(__("Add Payment"), add_payment);
			else frm.add_custom_button(__("Add Payment"), add_payment);
		}
	},
});
