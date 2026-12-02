frappe.query_reports["Outstanding Payments"] = {
	filters: [{ fieldname: "wedding", label: __("Wedding"), fieldtype: "Link", options: "Wedding" }],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.days_overdue > 0 && column.fieldname === "days_overdue") {
			value = `<span style="color: var(--red-500); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
