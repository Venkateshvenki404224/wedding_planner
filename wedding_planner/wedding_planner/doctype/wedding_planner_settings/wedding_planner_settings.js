// Settings form: a "Demo data" section with an explanation and one button, "Load demo data" or
// "Remove demo data", behind a confirm dialog. Nothing else to edit here, so Save is off.
frappe.ui.form.on("Wedding Planner Settings", {
	refresh(frm) {
		frm.disable_save();
		frappe.call({
			method: "wedding_planner.api.demo_status",
			callback({ message: st }) {
				if (!st) return;
				frm.demo_state = st;
				frm.set_df_property("demo_action", "label", st.loaded ? __("Remove demo data") : __("Load demo data"));
				frm.set_df_property("demo_action", "btn_size", "btn-default");
				frm.fields_dict.demo_help.$wrapper.html(
					`<p class="text-muted">${frappe.utils.escape_html(
						st.loaded
							? __("Demo data is loaded: the wedding {0}. Remove demo data deletes only the records marked as demo (the sample wedding, its items, needs, payments and events). Your own records stay.", [st.wedding])
							: __("Add a sample wedding with invented items and payments to try the app. You can remove it later; your own records stay.")
					)}</p>`
				);
			},
		});
	},

	demo_action(frm) {
		const st = frm.demo_state;
		if (!st) return;
		const label = st.loaded ? __("Remove demo data") : __("Load demo data");
		frappe.confirm(
			st.loaded ? __("Delete all demo records? Your own records stay.") : __("Add the sample wedding now?"),
			() =>
				frappe.call({
					method: st.loaded ? "wedding_planner.api.remove_demo_data" : "wedding_planner.api.load_demo_data",
					freeze: true,
					callback({ message }) {
						const esc = frappe.utils.escape_html;
						const m = message || {};
						const lines = [];
						if (m.message) lines.push(esc(m.message));
						if (m.deleted && typeof m.deleted === "object")
							lines.push(
								Object.entries(m.deleted)
									.map(([k, v]) => esc(k) + ": " + esc(String(v)))
									.join("<br>")
							);
						else if (!m.message)
							Object.entries(m).forEach(([k, v]) =>
								lines.push(esc(k) + ": " + esc(typeof v === "object" ? JSON.stringify(v) : String(v)))
							);
						if (Array.isArray(m.kept) && m.kept.length) lines.push(__("Kept: {0}", [m.kept.map(esc).join(", ")]));
						frappe.msgprint({ title: label, message: lines.join("<br><br>") || __("Done") });
						frm.reload_doc();
					},
				})
		);
	},
});
