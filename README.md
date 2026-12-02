<div align="center" markdown="1">

<a href="https://github.com/Venkateshvenki404224/wedding_planner">
    <img src=".github/logo.svg" height="96" alt="Wedding Planner logo">
</a>

<h1>Wedding Planner</h1>

**One budget. The whole family. Every rupee in its place.**

[![Release](https://img.shields.io/github/v/release/Venkateshvenki404224/wedding_planner?color=9C2242)](https://github.com/Venkateshvenki404224/wedding_planner/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-F6B83E)](LICENSE)
[![Frappe v16](https://img.shields.io/badge/Frappe-v16-0089FF)](https://github.com/frappe/frappe/tree/version-16)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776AB)](https://www.python.org/)
[![Desk only](https://img.shields.io/badge/UI-Frappe%20Desk%20only-561236)](#under-the-hood)

<div>
    <img width="1400" alt="Wedding Planner: the household workspace on a laptop and a phone" src=".github/screenshots/hero.png">
</div>

[Key Features](#key-features) - [Install](#getting-started-production) - [Add a family member](#add-a-family-member) - [Try it with demo data](#demo-data)

</div>

## Wedding Planner

Wedding Planner is a small, open-source Frappe app for one household planning a wedding. The admin sets the total budget. Everyone in the house adds what the wedding costs (the marriage hall, the pandit or priest, photography, catering, decoration, jewellery, clothes, invitations and so on) with an estimate, then the agreed price, then each payment as it is made. Anyone can also add a **need**, something the house says it needs, which an admin approves and turns into a cost item in one click.

One workspace shows the whole picture: budget, estimated, committed and paid, what is still to pay, which categories are over budget and what falls due in the next 14 days.

### Motivation

Wedding money usually lives in a notebook, three spreadsheets and a family group chat. Nobody knows what has really been booked, who paid the advance, or how much of the budget is left. Wedding Planner gives every member of the household one shared place to write things down, and one dashboard that adds it all up the same way for everyone. It is built entirely from standard Frappe Desk, so it is quick to set up, easy to change, and your data stays on your own site.

### Key Features

-   **Budget by category:** set a total budget and split it across 15 starting categories (hall, catering, pandit, photography, decoration and more). Rename, remove or re-split them; the percentages are **editable starting points, not advice**.
-   **Cost items from estimate to paid:** each item moves from Idea to Quoted, Booked and Paid. The app works out what is committed, paid and still to pay, and turns an item Paid by itself when the last payment lands.
-   **Payments by anyone:** record advances and balances in cash, UPI, card, cheque or bank transfer, including payments by a relative who has no login ("Paid by Demo Uncle").
-   **Needs and approvals:** anyone can ask for something; an admin approves or rejects it and turns it into a cost item, with a warning when that pushes a category over budget.
-   **One dashboard:** 10 number cards, 3 charts and 5 reports: Budget by Category, Paid by Person, Outstanding Payments, Needs Summary and Payments by Month.
-   **Kanban and calendar:** drag cost items across statuses (the app refuses "Booked" without an agreed price) and see every balance due date on a calendar.
-   **Made for the family's phones:** the workspace, lists and forms work at phone width; a need takes four fields.
-   **Try it in one click:** load an obviously fake demo wedding, then remove it with one click.

    <details>
    <summary>Screenshots</summary>

    <div>
        <img width="1400" alt="App icon on the Desk home" src=".github/screenshots/apps.png">
    </div>
    <div>
        <img width="1400" alt="Charts, shortcuts and reports on the workspace" src=".github/screenshots/charts.png">
    </div>
    <div>
        <img width="1400" alt="Budget by Category report" src=".github/screenshots/budget-by-category.png">
    </div>
    <div>
        <img width="1400" alt="Cost items on a Kanban board by status" src=".github/screenshots/kanban.png">
    </div>
    <div>
        <img width="1400" alt="A booked cost item with its payments" src=".github/screenshots/cost-item-form.png">
    </div>
    <div>
        <img width="1400" alt="Cost item list" src=".github/screenshots/cost-items.png">
    </div>
    <div>
        <img width="1400" alt="Outstanding Payments report" src=".github/screenshots/outstanding-payments.png">
    </div>
    <div>
        <img width="1400" alt="Paid by Person report" src=".github/screenshots/paid-by-person.png">
    </div>
    <div>
        <img width="1400" alt="Balance due dates on a calendar" src=".github/screenshots/calendar.png">
    </div>
    <div>
        <img width="1400" alt="Needs waiting for approval" src=".github/screenshots/needs.png">
    </div>
    <div>
        <img width="390" alt="The workspace on a phone" src=".github/screenshots/phone-workspace.png">
    </div>

    </details>

### Roles

| Role | Can do |
|---|---|
| **Wedding Member** | Add cost items, payments and needs; edit their own; see everything in the wedding |
| **Wedding Admin** | Everything a member can, plus set the budget, edit categories, approve needs and edit every entry |

Everyone with a wedding role sees every amount. Do not give the role to someone who should not see the money. More than one wedding can live on a site (for example two siblings); with a single wedding there is nothing to pick.

### Under the Hood

-   [Frappe Framework](https://github.com/frappe/frappe): the full-stack web framework the app runs on.
-   **Frappe Desk only:** DocTypes, a Workspace, Number Cards, Dashboard Charts, Script Reports, a Kanban board and a calendar view. No custom pages, no portal, no outside UI library.
-   **Totals on the server:** every amount is worked out on the server, never trusted from the browser, and covered by unit tests.
-   **Private by default:** attachments must be private files; the app makes no outside calls and sends no tracking.

### Compatibility

| Wedding Planner | Frappe | Python | Other apps |
| :-------------- | :----- | :----- | :--------- |
| `main` (v0.1.x) | version-16 | 3.14 | none needed |

Frappe v16 only.

## Getting Started (Production)

### On a Benchpress bench

The repository is public, so no deploy key is needed. In the bench terminal, from `~/frappe-bench`:

```bash
bench get-app https://github.com/Venkateshvenki404224/wedding_planner --branch main
bench --site <your-site> install-app wedding_planner
bench build --app wedding_planner
bench --site <your-site> migrate
benchctl restart all
```

On a small bench run `bench build --app wedding_planner`, never a bare `bench build`.

If you keep your own copy in a **private** repository, pick it on the New bench screen (Benchpress makes the read-only deploy key for you), or from the bench terminal:

```bash
benchctl private-app-key wedding-planner     # prints a public key: add it to the repo as a read-only deploy key
ssh -T git@wedding-planner                   # check: a greeting, then it closes
benchctl add-private-app git@wedding-planner:<your-org>/wedding_planner.git --branch main
```

`benchctl add-private-app` checks it can read the repo, then gets, installs, builds, migrates and restarts in order; add `--site <your-site>` if the bench has more than one site.

### Any Frappe v16 bench

1. Finish Frappe's setup wizard on the site first (country, currency, company details). Until it is done Frappe sends every user to the wizard.
2. Get the app and install it:

    ```bash
    bench get-app https://github.com/Venkateshvenki404224/wedding_planner --branch main
    bench --site <your-site> install-app wedding_planner
    bench --site <your-site> migrate
    ```

3. Open `/desk` and click the **Wedding Planner** icon, or go straight to `/desk/wedding-planner`.

Installing creates the two roles, the workspace, the number cards, the charts and the 15 default categories. There is nothing to set up by hand.

## Getting Started (Development)

1. [Set up a bench](https://docs.frappe.io/framework/user/en/installation) on the `version-16` branch and run `bench start`.
2. In a new terminal, from the `frappe-bench` folder:

    ```sh
    bench get-app https://github.com/Venkateshvenki404224/wedding_planner --branch main
    bench new-site wedding.localhost --install-app wedding_planner
    bench --site wedding.localhost set-config developer_mode 1
    bench browse wedding.localhost --user Administrator
    ```

3. Run the tests:

    ```sh
    bench --site wedding.localhost set-config allow_tests true
    bench --site wedding.localhost run-tests --app wedding_planner
    ```

## Using it

### Add a family member

1. Open `/desk/user` and click **Add User**. Fill in the email and first name.
2. In Roles, tick **Wedding Member**. Tick **Wedding Admin** as well for someone who sets the budget and approves needs.
3. Save. The person signs in at `/desk` and clicks the Wedding Planner icon.

Tips for the household:

-   A relative without a login can still be recorded as the payer: type their name in "Paid by (type a name if it was not you)" on the payment.
-   Cash counts as much as UPI. If you pay cash with no signal, enter the payment later and set the date to the day you really paid.
-   Attach quotes and receipts as **private** files (the default in the upload dialog). PDF and photos work best. Public files are refused.

### Demo data

Go to `/desk/wedding-planner-settings` and click **Load demo data**. It creates a clearly fake "Demo Wedding (sample data)" with items, payments and needs, so every card shows a number. Click **Remove demo data** in the same place to delete it again. Both buttons need the Wedding Admin or System Manager role. Load it on a trial site, not next to the real wedding you are planning.

### Giving someone access

A Desk user needs the **Wedding Member** or **Wedding Admin** role to open Wedding Planner. A user with neither role sees Frappe's standard "No permission" page; assign a role in User > Roles to fix it. Settings and demo data are for Wedding Admin only, so a Wedding Member who opens Settings sees the same standard page.

### Back up

Everything lives in the site database and its files, so a normal Frappe backup covers it:

```bash
bench --site <your-site> backup --with-files
```

The files appear under `sites/<your-site>/private/backups/`; copy them somewhere off the server. Restore with `bench --site <your-site> restore <path-to-database-backup>`. On a Benchpress bench there is no database root user, so use `benchctl restore <path-to-database-backup> --site <your-site>` instead.

### Uninstall

> [!WARNING]
> Uninstalling deletes every wedding, cost item, payment and need on the site. Back up first.

```bash
bench --site <your-site> uninstall-app wedding_planner
```

Frappe asks you to confirm and, unless you pass `--no-backup`, takes a backup first, but keep your own copy too. The two roles may stay on the site as plain roles; delete them in the Role list if you do not want them.

## License

[MIT](LICENSE). Built on the [Frappe Framework](https://github.com/frappe/frappe).

<br>
<br>
<div align="center" style="padding-top: 0.75rem;">
    <picture>
        <source media="(prefers-color-scheme: dark)" srcset=".github/benchpress-dark.png">
        <img src=".github/benchpress-light.png" alt="Benchpress" height="32"/>
    </picture>
</div>
