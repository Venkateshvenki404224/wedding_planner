// Payment form: only payable items in the item picker, a way back to the item, the currency sign in the label.
// Money fields show no currency sign while editable (Frappe shows it only on read only fields): put it in the label.
frappe.provide("wedding_planner");
wedding_planner.sign_label = function (field) {
	const c = frappe.boot.sysdefaults && frappe.boot.sysdefaults.currency;
	if (!field || !c || field.df.label.endsWith(")")) return;
	field.df.label = `${field.df.label} (${get_currency_symbol(c) || c})`;
	field.refresh();
};

// The item list (Quoted and Booked items only, see the field's link filter): the internal id dropped and the balance spelled out.
wedding_planner.tidy_item_link = function (field) {
	if (!field || !field.$input || field.__wp_tidy) return;
	field.__wp_tidy = true;
	const tidy = () =>
		field.$wrapper.find("[role=option] .small").each(function () {
			const parts = this.textContent.split(", ").filter((x) => x && !/^[A-Z]+-\d+$/.test(x));
			const last = parts[parts.length - 1];
			if (parts.length && /^[\d.]+$/.test(last)) {
				parts.pop();
				if (parseFloat(last) > 0) parts.push(__("To pay {0}", [format_currency(last, null, 0)]));
			}
			const text = parts.join(" | ");
			if (this.textContent !== text) this.textContent = text;
		});
	new MutationObserver(tidy).observe(field.$wrapper[0], { childList: true, subtree: true });
};

frappe.ui.form.on("Wedding Payment", {
	after_save(frm) {
		// the item's paid amount changed on the server: make it reload next time it opens
		frappe.model.remove_from_locals("Wedding Cost Item", frm.doc.cost_item);
	},
	refresh(frm) {
		wedding_planner.tidy_item_link(frm.fields_dict.cost_item);
		wedding_planner.sign_label(frm.fields_dict.amount);
		if (!frm.is_new() && frm.doc.cost_item) {
			frm.add_custom_button(__("Open Cost Item"), () =>
				frappe.set_route("Form", "Wedding Cost Item", frm.doc.cost_item)
			);
		}
	},
});
