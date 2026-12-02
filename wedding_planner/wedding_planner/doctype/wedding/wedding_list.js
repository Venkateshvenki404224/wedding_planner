// Wedding list: status colours and the admin menu item "Load demo data".
frappe.listview_settings["Wedding"] = {
	add_fields: ["status", "is_default"],
	get_indicator(doc) {
		const colors = { Planning: "blue", Completed: "green", Archived: "gray" };
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
	onload(listview) {
		if (!(frappe.user.has_role("Wedding Admin") || frappe.user.has_role("System Manager"))) return;
		listview.page.add_menu_item(__("Load demo data"), () => {
			frappe.confirm(
				__("Add a sample wedding with invented items and payments? You can remove it later."),
				() =>
					frappe.call({
						method: "wedding_planner.api.load_demo_data",
						freeze: true,
						callback() {
							frappe.show_alert({ message: __("Demo data loaded"), indicator: "green" });
							listview.refresh();
						},
					})
			);
		});
	},
};
