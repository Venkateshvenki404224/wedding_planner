# Wedding Planner

A Frappe app for one household planning a wedding: budget, cost items, payments and needs, all in the Desk. Frappe v16 only.

**Warning: uninstalling the app deletes all wedding data** (weddings, cost items, payments, needs, categories). Take a backup first, see "Back up" and "Uninstall".

Contents: [What it does](#what-it-does) | [Install](#install) | [Add a family member](#add-a-family-member) | [Demo data](#demo-data) | [Back up](#back-up) | [Uninstall](#uninstall) | [Giving someone access](#giving-someone-access)

Publisher: Benchpress. Licence: MIT.

## What it does

The owner sets a total budget for a wedding. Everyone in the household adds cost items (hall, priest or pandit, photography, catering, decoration, jewellery, clothes, invitations and so on) with an estimate, later an agreed amount, and payments as they are made. Anyone can also add a need: something the house says it needs, with a quantity and an expected amount, which an admin approves or rejects and can turn into a cost item.

The workspace at `/desk/wedding-planner` shows budget, estimated, agreed and paid amounts, what is still unpaid, what is over budget and what falls due soon, by category and by person. Reports, a Kanban board of items by status and a calendar of balance due dates open from the same workspace.

- Everything is standard Frappe Desk: lists, forms, reports, Number Cards, Dashboard Charts, a workspace. No custom pages, no portal, no outside UI library.
- More than one Wedding can exist, for example two siblings. Every item belongs to a Wedding. With a single wedding there is nothing to pick: it is the default.
- Amounts use the site's default currency (INR for an Indian site). Totals are worked out on the server.
- The app makes no outside calls and sends no tracking. Your data stays on your site.
- Starts with 15 categories you can rename, remove or re-split. Each has a percentage of the budget. Those percentages are **editable starting points, not advice**.

Two roles:

- **Wedding Member**: adds cost items, payments and needs, edits their own, and sees everything in the wedding.
- **Wedding Admin**: sets the budget, edits categories, approves needs and edits all entries.

Everyone with a wedding role sees every amount. Do not give the role to someone who should not see the money.

## Install

Requires a Frappe v16 site and nothing else.

1. Finish Frappe's setup wizard on the site first (country, currency, company details). Until it is done Frappe sends every user to the wizard, whatever the app does.
2. From your bench folder, get the app and install it on the site:

```
bench get-app https://github.com/Venkateshvenki404224/wedding_planner --branch main
bench --site <your-site> install-app wedding_planner
bench --site <your-site> migrate
```

3. Open `https://<your-site>/desk` and choose "Wedding Planner" in the sidebar, or go straight to `/desk/wedding-planner`.

Installing creates the two roles, the workspace, the number cards, the charts and the 15 default categories. There is nothing to set up by hand.

To add it to a Benchpress bench from a private repository, either pick the repository on the New bench screen (Benchpress makes the read-only deploy key for you), or from the bench terminal:

```
benchctl private-app-key wedding-planner     # prints a public key: add it to the repo as a read-only deploy key
ssh -T git@wedding-planner                   # check: a greeting, then it closes
benchctl add-private-app git@wedding-planner:<your-org>/wedding_planner.git --branch main
```

`benchctl add-private-app` checks it can read the repo, then gets, installs, builds, migrates and restarts in order; add `--site <your-site>` if the bench has more than one site. Run `bench build --app wedding_planner`, never a bare `bench build`, on a small bench.

## Add a family member

1. Open `/desk/user` and click Add User. Fill in the email and first name.
2. In Roles, tick **Wedding Member**. Tick **Wedding Admin** as well for someone who sets the budget and approves needs.
3. Save. The person signs in at `/desk` and finds Wedding Planner in the sidebar.

Tips for the household:

- A relative without a login can still be recorded as the payer: type their name in "Paid by (name, if no login)" on the payment.
- Cash counts as much as UPI. If you pay cash with no signal, note it and enter the payment later, setting the date field to the day you really paid.
- Attach quotes and receipts as **private** files (the default in the upload dialog). Good types are PDF and photos (JPG, PNG). Public files are refused.

## Demo data

To try the app with invented sample data, go to `/desk/wedding-planner-settings` (or the Wedding list menu) and click **Load demo data**. It creates a clearly fake "Demo Wedding" with items, payments and needs, so every card on the workspace shows a number. Click **Remove demo data** in the same place to delete it again. Both buttons need the Wedding Admin or System Manager role.

Load demo data on a trial site, not next to the real wedding you are planning.

## Back up

Everything lives in the site database and its files, so a normal Frappe backup covers it:

```
bench --site <your-site> backup --with-files
```

The files appear under `sites/<your-site>/private/backups/`. Copy them somewhere off the server. You can also use Desk: Settings, then Download Backups. Restore with `bench --site <your-site> restore <path-to-database-backup>`. On a Benchpress bench there is no database root user, so use `benchctl restore <path-to-database-backup> --site <your-site>` instead.

## Uninstall

**Uninstalling deletes every wedding, item, payment and need on the site.** Back up first (see above), then:

```
bench --site <your-site> uninstall-app wedding_planner
```

Frappe asks you to confirm and, unless you pass `--no-backup`, takes a backup first, but keep your own copy too. The two roles (Wedding Member, Wedding Admin) may stay on the site as plain roles; delete them in the Role list if you do not want them.

## Giving someone access

A Desk user needs the **Wedding Member** or **Wedding Admin** role to open Wedding Planner. A user with neither role sees Frappe's standard "No permission" page; assign a role in User > Roles to fix it. A Wedding Member who opens the Settings page (`/desk/wedding-planner-settings`) gets the same standard page, because Settings and demo data are for Wedding Admin only. This is core Frappe behaviour for a page the user may not open, so the app does not replace it.
