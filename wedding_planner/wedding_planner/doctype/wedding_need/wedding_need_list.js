// Need list: Requested orange, Approved blue, Bought green, Rejected grey.
frappe.listview_settings["Wedding Need"] = {
	// Phone: a long category name widens the whole list past the screen and hides the amount and status
	// (found in the T-14 phone check). Shorten it on phones only; the full name stays in the title tooltip.
	formatters: {
		category(value) {
			if (!value) return "";
			const txt = frappe.is_mobile() && value.length > 11 ? value.slice(0, 10) + "\u2026" : value;
			const e = frappe.utils.escape_html;
			return `<a class="filterable ellipsis" title="${e(value)}" data-filter="category,=,${e(value)}">${e(txt)}</a>`;
		},
	},
	hide_name_column: true,
	add_fields: ["status", "cost_item"],
	get_indicator(doc) {
		const colors = { Requested: "orange", Approved: "blue", Bought: "green", Rejected: "gray" };
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
