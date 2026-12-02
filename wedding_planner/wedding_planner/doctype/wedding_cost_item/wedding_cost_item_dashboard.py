from frappe import _


def get_data():
	return {
		"fieldname": "cost_item",
		"transactions": [
			{"label": _("Money"), "items": ["Wedding Payment"]},
			{"label": _("Planning"), "items": ["Wedding Need"]},
		],
	}
