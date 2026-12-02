from frappe import _


def get_data():
	return {
		"fieldname": "wedding",
		"transactions": [
			{"label": _("Money"), "items": ["Wedding Cost Item", "Wedding Payment"]},
			{"label": _("Planning"), "items": ["Wedding Need", "Wedding Event"]},
		],
	}
