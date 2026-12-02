frappe.query_reports["Paid by Person"] = {
	filters: [
		{ fieldname: "wedding", label: __("Wedding"), fieldtype: "Link", options: "Wedding" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
	],
};
