"""The demo data table of Wedding Planner. Everything here is invented.

No real person, business, address, community or place of worship. Vendors are called
"Sample ..." or "Demo ...", phones are "+91 00000 000NN". Dates are offsets in days
from the day of the load, so the picture (what is overdue, what is due soon) is the same
on any load date. Amounts are whole rupees in the site's currency.

The module has no frappe import and no database access: ``tests/test_demo.py`` checks
the table and the EXPECTED dict below against an independent sum.

How the rows are used (loader.py):
- Category number ``cat`` (0 to 14) is the position among the active categories in
  creation order (the 15 defaults in install.py order, when none was renamed or deleted:
  0 Venue, 1 Catering, 2 Decoration, 3 Photography, 4 Jewellery, 5 Clothes, 6 Makeup,
  7 Pandit, 8 Invitations, 9 Music, 10 Transport, 11 Accommodation, 12 Return gifts,
  13 Honeymoon, 14 Miscellaneous). Nothing depends on a category name.
- Status "Paid" rows are inserted Booked and become Paid through their payments.
  Status "Cancelled" rows are inserted Idea and set Cancelled after the payments.
- Rows with ``need`` set are not inserted directly: they are created by
  create_cost_item_from_need from the approved need of that number (status Idea,
  estimate = quantity x amount each).
"""

# Wedding -------------------------------------------------------------------

DEMO_TITLE = "Demo Wedding (sample data)"
WEDDING_DAYS_AHEAD = 90
TOTAL_BUDGET = 1200000
WEDDING_NOTE = "Sample data. Not a real wedding. Remove it from the Wedding Planner Settings page."

# (event name, days from today)
EVENTS = [
    ("Engagement", 60),
    ("Haldi and Mehendi", 88),
    ("Main Ceremony", 90),
    ("Reception", 91),
]

# Event of the items of a category number (index into EVENTS, or None).
EVENT_OF_CAT = {0: 2, 1: 2, 2: 2, 3: 2, 4: 0, 5: 2, 6: 1, 7: 2, 8: None, 9: 3,
                10: 2, 11: 2, 12: 3, 13: None, 14: None}

# Invented vendor per category number (None = no vendor).
VENDOR_OF_CAT = {0: "Sample Banquets", 1: "Sample Caterers", 2: "Demo Decorators",
                 3: "Demo Studio", 4: "Sample Jewellers", 5: "Sample Tailors",
                 6: "Demo Makeup Studio", 7: "Sample Priest Services", 8: "Sample Printers",
                 9: "Demo Sound Systems", 10: "Sample Travels", 11: "Sample Guest House",
                 12: "Demo Gift Traders", 13: "Sample Holidays", 14: None}

# Cost items -------------------------------------------------------------------
# (no, title, cat, status, estimate, agreed, due_days, paid_total, paid_count, need)
# due_days: balance due date as days from today (negative = overdue), None = no date.
# paid_total is split into paid_count payments (see payment_plan).

ITEMS = [
    (1, "Main hall rental", 0, "Paid", 100000, 100000, None, 100000, 8, None),
    (2, "Hall extra hours for the reception", 0, "Booked", 40000, 42000, 30, 20000, 4, None),
    (3, "Hall power backup quote", 0, "Quoted", 20000, 0, None, 0, 0, None),
    (4, "Backup hall enquiry", 0, "Idea", 3000, 0, None, 0, 0, None),
    (5, "Wedding lunch catering", 1, "Booked", 160000, 180000, -10, 90000, 6, None),
    (6, "Reception dinner catering", 1, "Booked", 110000, 120000, 60, 0, 0, None),
    (7, "Live counters (chaat and ice cream)", 1, "Booked", 25000, 24000, 40, 0, 0, None),
    (8, "Tea and snacks for Haldi", 1, "Paid", 10000, 12000, None, 12000, 5, None),
    (9, "Mandap and stage flowers", 2, "Booked", 40000, 45000, 5, 15000, 3, None),
    (10, "Entrance arch", 2, "Quoted", 12000, 0, None, 0, 0, None),
    (11, "Fairy lights for the house", 2, "Idea", 8000, 0, None, 0, 0, 1),
    (12, "Balloon backdrop", 2, "Cancelled", 6000, 0, None, 0, 0, None),
    (13, "Photo and video package", 3, "Booked", 50000, 55000, 13, 20000, 4, None),
    (14, "Pre-wedding shoot", 3, "Paid", 8000, 8000, None, 8000, 3, None),
    (15, "Drone coverage", 3, "Quoted", 4000, 0, None, 0, 0, None),
    (16, "Photo album prints", 3, "Idea", 3000, 0, None, 0, 0, None),
    (17, "Bridal gold set", 4, "Booked", 75000, 80000, 60, 40000, 5, None),
    (18, "Groom ring and chain", 4, "Paid", 25000, 25000, None, 25000, 5, None),
    (19, "Silver gifts for relatives", 4, "Booked", 15000, 14000, 30, 0, 0, None),
    (20, "Imitation set for the sister", 4, "Booked", 10000, 9000, 40, 0, 0, None),
    (21, "Bridal lehenga", 5, "Booked", 55000, 60000, 9, 30000, 5, None),
    (22, "Groom sherwani", 5, "Booked", 28000, 30000, 45, 0, 0, None),
    (23, "Family outfits", 5, "Paid", 20000, 22000, None, 22000, 6, None),
    (24, "Saree set for relatives", 5, "Idea", 18000, 0, None, 0, 0, 0),
    (25, "Bridal makeup artist", 6, "Booked", 14000, 15000, 3, 7000, 3, None),
    (26, "Mehendi artist", 6, "Paid", 6000, 6000, None, 6000, 3, None),
    (27, "Hair styling trial", 6, "Quoted", 3000, 0, None, 0, 0, None),
    (28, "Makeup for family", 6, "Idea", 4000, 0, None, 0, 0, None),
    (29, "Priest for the ceremony", 7, "Booked", 11000, 11000, -3, 5000, 3, None),
    (30, "Puja items", 7, "Paid", 4000, 4500, None, 4500, 3, None),
    (31, "Ritual items extras", 7, "Idea", 2000, 0, None, 0, 0, None),
    (32, "Second priest", 7, "Cancelled", 5000, 0, None, 0, 0, None),
    (33, "Printed invitation cards", 8, "Booked", 12000, 12000, 50, 0, 0, None),
    (34, "Digital invitation video", 8, "Paid", 2500, 2500, None, 2500, 2, None),
    (35, "Invitation envelopes and boxes", 8, "Quoted", 3000, 0, None, 0, 0, None),
    (36, "Thank-you cards", 8, "Cancelled", 1500, 0, None, 0, 0, None),
    (37, "DJ and sound", 9, "Booked", 13000, 14000, 35, 0, 0, None),
    (38, "Dhol players", 9, "Booked", 6000, 6000, 33, 0, 0, None),
    (39, "Playlist and mic rental", 9, "Idea", 3000, 0, None, 0, 0, None),
    (40, "Backup speaker", 9, "Cancelled", 3000, 0, None, 0, 0, None),
    (41, "Baraat vehicle decoration", 10, "Booked", 7000, 7000, 22, 0, 0, None),
    (42, "Guest buses", 10, "Paid", 9000, 9000, None, 9000, 4, None),
    (43, "Airport pickups", 10, "Quoted", 4000, 0, None, 0, 0, None),
    (44, "Fuel allowance", 10, "Idea", 2000, 0, None, 0, 0, None),
    (45, "Guest rooms block", 11, "Booked", 14000, 14000, 25, 0, 0, None),
    (46, "Extra rooms for relatives", 11, "Quoted", 6000, 0, None, 0, 0, None),
    (47, "Room decoration", 11, "Idea", 1500, 0, None, 0, 0, None),
    (48, "Welcome kits", 11, "Paid", 2000, 2000, None, 2000, 2, None),
    (49, "Return gift boxes", 12, "Booked", 18000, 18000, 28, 0, 0, None),
    (50, "Gift bags", 12, "Quoted", 5000, 0, None, 0, 0, None),
    (51, "Sweets boxes", 12, "Paid", 8000, 8000, None, 8500, 4, None),  # the one overpaid item
    (52, "Potted plants as gifts", 12, "Idea", 4000, 0, None, 0, 0, 2),
    (53, "Flight tickets", 13, "Booked", 28000, 30000, 80, 0, 0, None),
    (54, "Resort stay", 13, "Quoted", 22000, 0, None, 0, 0, None),
    (55, "Travel insurance", 13, "Idea", 2000, 0, None, 0, 0, None),
    (56, "Spa package", 13, "Booked", 4000, 4000, None, 0, 0, None),
    (57, "Emergency fund", 14, "Idea", 20000, 0, None, 0, 0, None),
    (58, "Tips and small payments", 14, "Quoted", 10000, 0, None, 0, 0, None),
    (59, "Tailor alterations", 14, "Paid", 3500, 3500, None, 3500, 3, None),
    (60, "Welcome gifts for staff", 14, "Booked", 6000, 6000, None, 0, 0, None),
]

# Needs --------------------------------------------------------------------------
# (item_name, cat, quantity, amount_each, final_status, needed_by_days, reason)
# The first three are Approved and become cost items (ITEMS rows 24, 11, 52, via "need").

NEEDS = [
    ("Saree set for relatives", 5, 6, 3000, "Approved item", 60, "Needed for the ceremony."),
    ("Fairy lights for the house", 2, 4, 2000, "Approved item", 80, "Fine, within the decoration budget."),
    ("Potted plants as gifts", 12, 40, 100, "Approved item", 85, "Approved."),
    ("Dance floor lighting", 9, 1, 7000, "Approved", 88, "Approved, to be booked later."),
    ("Gift shawls", 5, 10, 900, "Approved", 70, "Approved."),
    ("Cooling fans for the hall", 0, 6, 1200, "Approved", 86, "Approved."),
    ("Extra chairs for guests", 0, 50, 150, "Requested", 85, None),
    ("Welcome signboard", 2, 2, 1500, "Requested", 80, None),
    ("Return gift hampers", 12, 30, 400, "Requested", 85, None),
    ("Spare tent covers", 14, 4, 800, "Requested", 75, None),
    ("Bridal shoes", 5, 1, 4000, "Requested", 60, None),
    ("Fireworks show", 14, 1, 30000, "Rejected", 90, "Over budget and not allowed at the hall."),
    ("Helicopter entry", 10, 1, 90000, "Rejected", 90, "Too expensive."),
    ("Candles and diyas", 2, 50, 40, "Bought", 50, "Approved."),
    ("Guest welcome drinks", 11, 1, 3000, "Bought", 60, "Approved."),
]

STATUS_COUNTS_ITEMS = {"Idea": 12, "Quoted": 10, "Booked": 22, "Paid": 12, "Cancelled": 4}
STATUS_COUNTS_NEEDS = {"Requested": 5, "Approved without item": 3, "Approved with item": 3,
                       "Rejected": 2, "Bought": 2}

PAYMENT_MODES = ("Cash", "UPI", "Bank transfer", "Card", "Cheque", "Other")
# Payers cycle: the loading user, then three free-text names.
PAYER_NAMES = (None, "Demo Parent", "Demo Sibling A", "Demo Grandparent")


def payment_plan():
    """The payments, in a fixed order: dicts with item_no, amount, days_ago (1 to 75),
    mode, payer_name (None = the loading user) and reference (None for cash).

    An item's total is split into equal whole-rupee parts, the last part takes the rest.
    """
    plan = []
    n = 0
    for row in ITEMS:
        no, paid_total, paid_count = row[0], row[7], row[8]
        if not paid_count:
            continue
        base = paid_total // paid_count
        for k in range(paid_count):
            amount = base if k < paid_count - 1 else paid_total - base * (paid_count - 1)
            mode = PAYMENT_MODES[n % 6]
            plan.append({
                "item_no": no,
                "amount": amount,
                "days_ago": 1 + (no * 13 + k * 29) % 75,
                "mode": mode,
                "payer_name": PAYER_NAMES[n % 4],
                "reference": None if mode == "Cash" else "DEMO-REF-%04d" % (n + 1),
            })
            n += 1
    return plan


# EXPECTED: the totals of the freshly loaded wedding (plan 3.2), worked out by hand ------
# Default percents give these category budgets (12,00,000 x percent):
#   Venue 1,68,000; Catering 2,76,000; Decoration 84,000; Photography 72,000;
#   Jewellery 1,44,000; Clothes 1,20,000; Makeup 36,000; Pandit 24,000; Invitations
#   24,000; Music 24,000; Transport 24,000; Accommodation 24,000; Return gifts 36,000;
#   Honeymoon 60,000; Miscellaneous 84,000. They sum to 12,00,000.
#
# Per category (not Cancelled): estimate / expected cost (agreed if > 0 else estimate) /
# committed (agreed of Booked and Paid). Thousands of rupees.
#   Venue        163    / 165   / 142
#   Catering     305    / 336   / 336   (over budget: 336 > 276)
#   Decoration    60    /  65   /  45
#   Photography   65    /  70   /  63
#   Jewellery    125    / 128   / 128
#   Clothes      121    / 130   / 112   (over budget: 130 > 120)
#   Makeup        27    /  28   /  21
#   Pandit        17    /  17.5 /  15.5
#   Invitations   17.5  /  17.5 /  14.5
#   Music         22    /  23   /  20
#   Transport     22    /  22   /  16
#   Accommodation 23.5  /  23.5 /  16
#   Return gifts  35    /  35   /  26
#   Honeymoon     56    /  58   /  34
#   Misc          39.5  /  39.5 /   9.5
# Estimated   = 1,098,500   Expected cost = 1,158,000   Committed = 998,500
# Budget left = 1,200,000 - 1,158,000 = 42,000.
# Paid: the 12 Paid items hold 203,000 (the overpaid Sweets boxes took 8,500 on 8,000);
# the 8 part-paid Booked items hold 20+90+15+20+40+30+7+5 = 227 thousand. Paid = 430,000.
# Balance to pay = agreed of the 22 Booked items (796,000) - paid on them (227,000) = 569,000.
# Due in 14 days (Booked, balance > 0, due <= today + 14, overdue included):
#   Wedding lunch catering -10 days: 90,000; Priest -3: 6,000; Flowers +5: 30,000;
#   Photo package +13: 35,000; Lehenga +9: 30,000; Makeup artist +3: 8,000 = 199,000.
# Needs waiting for approval = the 5 Requested needs. Days to wedding = 90.
EXPECTED = {
    "title": DEMO_TITLE,
    "budget": 1200000.0,
    "allocated": 1200000.0,
    "unallocated": 0.0,
    "estimated": 1098500.0,
    "committed": 998500.0,
    "paid": 430000.0,
    "balance_to_pay": 569000.0,
    "expected_cost": 1158000.0,
    "budget_left": 42000.0,
    "categories_over_budget": 2,
    "due_in_14_days": 199000.0,
    "needs_waiting": 5,
    "days_to_wedding": 90,
}

EXPECTED_COUNTS = {
    "events": 4,
    "items": 60,
    "payments": 81,
    "needs": 15,
    "part_paid_items": 8,
    "overpaid_items": 1,
    "overdue_booked": 2,
    "due_soon_booked": 4,
}
