// Calendar of cost items: one event on each balance due date.
frappe.views.calendar["Wedding Cost Item"] = {
	field_map: {
		start: "balance_due_date",
		end: "balance_due_date",
		id: "name",
		title: "title",
		allDay: "allDay",
	},
	get_events_method: "frappe.desk.calendar.get_events",
	filters: [{ fieldtype: "Link", fieldname: "wedding", options: "Wedding", label: __("Wedding") }],
};
