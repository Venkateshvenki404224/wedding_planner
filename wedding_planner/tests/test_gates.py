"""Static gates of plan section 10.1 G11 and G12, plus the whitelisted set (ticket T-11).

The expected set below is plan section 3.1. Add a whitelisted method and this file fails
until the set (and the plan) are updated on purpose.

Run on wptest.localhost only:
    benchl --site wptest.localhost run-tests --module wedding_planner.tests.test_gates
"""

import ast
import os
import re

import frappe

from wedding_planner import api
from wedding_planner.tests.utils import NOROLE, WeddingTestCase

READ = ["GET", "POST"]
WRITE = ["POST"]
EXPECTED = {
    "wedding_planner.api.get_default_wedding": READ,
    "wedding_planner.api.wedding_totals": READ,
    "wedding_planner.api.card_total_budget": READ,
    "wedding_planner.api.card_estimated": READ,
    "wedding_planner.api.card_committed": READ,
    "wedding_planner.api.card_paid": READ,
    "wedding_planner.api.card_balance_to_pay": READ,
    "wedding_planner.api.card_budget_left": READ,
    "wedding_planner.api.card_categories_over_budget": READ,
    "wedding_planner.api.card_due_14_days": READ,
    "wedding_planner.api.card_needs_waiting": READ,
    "wedding_planner.api.card_days_to_wedding": READ,
    "wedding_planner.api.card_default_wedding": READ,
    "wedding_planner.api.create_cost_item_from_need": WRITE,
    "wedding_planner.api.demo_status": READ,
    "wedding_planner.api.load_demo_data": WRITE,
    "wedding_planner.api.remove_demo_data": WRITE,
}
ARGS = {"create_cost_item_from_need": ("zz-none",)}
FORBIDDEN_CALLS = ("allow_guest", "ignore_permissions", "frappe.db.sql", "frappe.set_user")
NETWORK_IMPORT = re.compile(r"^\s*(import|from)\s+(requests|urllib|httpx|frappe\.integrations)\b", re.M)
BRAND = re.compile(r"selfmade|ninja|\bSNA\b|\bLabs?\b", re.I)
MAX_JS_LINES = 150


def package_dir():
    return frappe.get_app_path("wedding_planner")


def repo_root():
    return os.path.dirname(package_dir())


def files(root, exts, skip_tests=True):
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules", ".git", "public")
                   and not (skip_tests and d == "tests")]
        for n in names:
            if n.endswith(exts):
                yield os.path.join(base, n)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def whitelisted_in_source():
    """{dotted name: methods list} for every @frappe.whitelist in the package, from the AST."""
    found = {}
    for path in files(package_dir(), (".py",)):
        module = "wedding_planner." + os.path.relpath(path, package_dir())[:-3].replace(os.sep, ".")
        module = module.removesuffix(".__init__")
        for node in ast.walk(ast.parse(read(path))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                call = dec if isinstance(dec, ast.Call) else None
                target = call.func if call else dec
                if ast.unparse(target) in ("frappe.whitelist", "whitelist"):
                    methods = None
                    for kw in call.keywords if call else []:
                        if kw.arg == "methods":
                            methods = ast.literal_eval(kw.value)
                    found[f"{module}.{node.name}"] = methods
    return found


class TestWhitelistedSet(WeddingTestCase):
    def test_set_equals_plan_3_1(self):
        found = whitelisted_in_source()
        self.assertEqual(sorted(found), sorted(EXPECTED), "whitelisted methods differ from plan section 3.1")

    def test_http_verbs_are_declared_and_right(self):
        for name, methods in whitelisted_in_source().items():
            self.assertEqual(methods, EXPECTED[name], name)

    def test_registry_matches_source(self):
        """What Frappe really registered at import time equals the source scan."""
        live = {f"{fn.__module__}.{fn.__name__}" for fn in frappe.whitelisted if fn.__module__.startswith("wedding_planner")}
        self.assertEqual(live, set(EXPECTED))
        for fn in frappe.whitelisted:
            if fn.__module__.startswith("wedding_planner"):
                self.assertNotIn(fn, frappe.guest_methods, fn.__name__)

    def test_every_method_refuses_a_user_without_a_wedding_role(self):
        frappe.set_user(NOROLE)
        for name in EXPECTED:
            short = name.rsplit(".", 1)[1]
            with self.assertRaises(frappe.PermissionError, msg=short):
                getattr(api, short)(*ARGS.get(short, ()))

    def test_every_method_refuses_guest(self):
        frappe.set_user("Guest")
        for name in EXPECTED:
            short = name.rsplit(".", 1)[1]
            with self.assertRaises(frappe.PermissionError, msg=short):
                getattr(api, short)(*ARGS.get(short, ()))


class TestGreps(WeddingTestCase):
    """G11 and G12 against the files on disk."""

    def test_no_forbidden_calls_outside_tests(self):
        for path in files(package_dir(), (".py",)):
            text = read(path)
            for bad in FORBIDDEN_CALLS:
                self.assertNotIn(bad, text, f"{bad} in {path}")

    def test_no_network_imports(self):
        for path in files(package_dir(), (".py",), skip_tests=False):
            self.assertFalse(NETWORK_IMPORT.search(read(path)), path)

    def test_no_custom_ui_surfaces(self):
        root, pkg = repo_root(), package_dir()
        for rel in ("page", "www", "templates/pages", "public/js", "public/css"):
            self.assertFalse(os.path.exists(os.path.join(pkg, rel)), rel)
        for base, _d, names in os.walk(root):
            if any(p in base for p in (".git", "node_modules", "__pycache__")):
                continue
            self.assertNotIn("package.json", names, base)
            self.assertNotIn("page", [d for d in _d if base.endswith("wedding_planner")], base)

    def test_public_holds_only_the_logo(self):
        found = []
        for base, _d, names in os.walk(os.path.join(package_dir(), "public")):
            found += [os.path.relpath(os.path.join(base, n), package_dir()) for n in names]
        self.assertEqual(found, [os.path.join("public", "images", "wedding-planner.svg")])

    def test_js_files_are_small(self):
        js = list(files(package_dir(), (".js",)))
        self.assertTrue(js)
        for path in js:
            self.assertLess(len(read(path).splitlines()), MAX_JS_LINES, path)

    def test_no_external_script_or_stylesheet_links(self):
        for path in files(package_dir(), (".js", ".html", ".css", ".py")):
            self.assertNotRegex(read(path), r"https?://(?!www\.w3\.org)[^\s\"']+\.(js|css)\b", path)

    def test_no_forbidden_brand_words(self):
        for path in list(files(package_dir(), (".py", ".js", ".json", ".txt", ".html", ".svg", ".md"))) + [
            os.path.join(repo_root(), n) for n in ("README.md", "pyproject.toml", "LICENSE") if os.path.exists(os.path.join(repo_root(), n))
        ]:
            m = BRAND.search(read(path))
            self.assertIsNone(m, f"{m and m.group(0)} in {path}")
