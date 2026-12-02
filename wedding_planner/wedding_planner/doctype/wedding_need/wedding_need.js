// Money fields show no currency sign while editable (Frappe shows it only on read only fields): put it in the label.
frappe.provide("wedding_planner");
wedding_planner.sign_label = function (field) {
	const c = frappe.boot.sysdefaults && frappe.boot.sysdefaults.currency;
	if (!field || !c || field.df.label.endsWith(")")) return;
	field.df.label = `${field.df.label} (${get_currency_symbol(c) || c})`;
	field.refresh();
};

// Need form: admin buttons Approve / Reject / Create Cost Item, owner button Mark as Bought.
const WP_ADMIN_ROLES = ["Wedding Admin", "System Manager"];

function wp_is_admin() {
	return WP_ADMIN_ROLES.some((r) => frappe.user.has_role(r));
}

function wp_decide(frm, status, extra) {
	return frm.set_value(Object.assign({ status }, extra || {})).then(() => frm.save());
}

frappe.ui.form.on("Wedding Need", {
	refresh(frm) {
		wedding_planner.sign_label(frm.fields_dict.expected_each);
		const admin = wp_is_admin();
		if (!frm.is_new() && !admin && frm.doc.status !== "Requested") {
			["item_name", "category", "quantity", "expected_each", "needed_by"].forEach((f) =>
				frm.set_df_property(f, "read_only", 1)
			);
		}
		if (frm.is_new() || frm.is_dirty()) return;
		const s = frm.doc.status;
		if (admin && s === "Requested") {
			frm.add_custom_button(__("Approve"), () => wp_decide(frm, "Approved"));
			frm.add_custom_button(__("Reject"), () =>
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(v) => wp_decide(frm, "Rejected", { decision_reason: v.reason }),
					__("Reject need")
				)
			);
		}
		if (admin && s === "Approved" && !frm.doc.cost_item) {
			frm.add_custom_button(__("Create Cost Item"), () =>
				frappe.call({
					method: "wedding_planner.api.create_cost_item_from_need",
					args: { need: frm.doc.name },
					freeze: true,
					callback: (r) => {
						if (r.message && r.message.cost_item)
							frappe.show_alert({ message: __("Created cost item {0}", [r.message.cost_item]), indicator: "green" });
						frm.reload_doc();
					},
				})
			);
		}
		if (s === "Approved" && (admin || frm.doc.owner === frappe.session.user)) {
			frm.add_custom_button(__("Mark as Bought"), () => wp_decide(frm, "Bought"));
		}
	},
});
