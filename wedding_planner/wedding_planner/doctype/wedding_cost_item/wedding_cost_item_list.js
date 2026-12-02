// Cost Item list: colours of plan screen 6 (Cancelled grey, Overdue/Overpaid red, Paid green,
// Part paid orange, Booked yellow, Idea/Quoted blue).
frappe.listview_settings["Wedding Cost Item"] = {
	// Phone: a long category name widens the whole list past the screen and hides the amount and status
	// (found in the T-14 phone check). Shorten it on phones only; the full name stays in the title tooltip.
	formatters: {
		category(value) {
			if (!value) return "";
			const txt = frappe.is_mobile() && value.length > 12 ? value.slice(0, 11) + "\u2026" : value;
			const e = frappe.utils.escape_html;
			return `<a class="filterable ellipsis" title="${e(value)}" data-filter="category,=,${e(value)}">${e(txt)}</a>`;
		},
		// Zero money is noise on an Idea or Quoted item: blank on the desktop list; on a phone the
		// amount under the title says what it is ("Agreed ..." or "Not agreed").
		agreed_amount(value, df, doc) {
			if (frappe.is_mobile()) {
				return value
					? __("Agreed {0}", [format_currency(value, doc.currency, 0)])
					: `<span class="text-muted">${__("Not agreed")}</span>`;
			}
			return value ? frappe.format(value, df, { inline: true }, doc) : "";
		},
		balance(value, df, doc) {
			return value ? frappe.format(value, df, { inline: true }, doc) : "";
		},
		paid_amount(value, df, doc) {
			return value ? frappe.format(value, df, { inline: true }, doc) : "";
		},
	},
	hide_name_column: true,
	add_fields: ["status", "payment_state", "balance", "balance_due_date", "agreed_amount", "currency"],
	get_indicator(doc) {
		const f = (s) => "status,=," + s;
		if (doc.status === "Cancelled") return [__("Cancelled"), "gray", f("Cancelled")];
		if (doc.payment_state === "Overpaid")
			return [__("Overpaid"), "red", "payment_state,=,Overpaid"];
		if (doc.status === "Booked" && doc.balance > 0 && doc.balance_due_date < frappe.datetime.get_today())
			return [__("Overdue"), "red", f("Booked")];
		if (doc.status === "Paid") return [__("Paid"), "green", f("Paid")];
		if (doc.payment_state === "Part paid") return [__("Part paid"), "orange", "payment_state,=,Part paid"];
		if (doc.status === "Booked") return [__("Booked"), "yellow", f("Booked")];
		return [__(doc.status), "blue", f(doc.status)];
	},
};
