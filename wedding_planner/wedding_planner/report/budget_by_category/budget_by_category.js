frappe.query_reports["Budget by Category"] = {
	filters: [{ fieldname: "wedding", label: __("Wedding"), fieldtype: "Link", options: "Wedding" }],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.position === __("Over budget") && ["budget_left", "position", "expected_cost"].includes(column.fieldname)) {
			value = `<span style="color: var(--red-500); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
