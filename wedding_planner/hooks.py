app_name = "wedding_planner"
app_title = "Wedding Planner"
app_publisher = "Benchpress"
app_description = "Budget, cost items, payments and needs for a household planning a wedding."
app_email = "hello@benchpress.example.com"
app_license = "MIT"

# No required_apps: runs on a fresh Frappe site (no ERPNext).

# Install, migrate and uninstall (plan 2.7). They only seed categories and the default wedding.
after_install = "wedding_planner.install.after_install"
after_sync = "wedding_planner.install.after_sync"
after_migrate = "wedding_planner.install.after_migrate"
before_uninstall = "wedding_planner.install.before_uninstall"

# Files on wedding records must be private.
doc_events = {"File": {"validate": "wedding_planner.files.refuse_public"}}

# The v16 apps screen.
add_to_apps_screen = [
	{
		"name": "wedding_planner",
		"logo": "/assets/wedding_planner/images/wedding-planner.svg",
		"title": "Wedding Planner",
		"route": "/desk/wedding-planner",
		"has_permission": "wedding_planner.permissions.has_app_permission",
		"sequence_id": 100,
	}
]
