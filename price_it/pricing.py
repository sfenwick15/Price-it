"""Price It — quote maths.

The one worked example from the Price It Right book, which must stay
consistent everywhere:

    £52,000 target income + £18,000 overheads = £70,000 needed
    £70,000 / 190 billable days = £368.42/day floor
    190 days x 7 hours = 1,330 billable hours = £52.63/hour
    (unrounded £52.6316/hour)

Worked job:
    materials £850 at 15% markup        = £977.50
    consumables                          = £35.00
    travel                               = £45.00
    labour 20 hours at £52.63           = £1,052.63
    subtotal                             = £2,110.13
    contingency 10%                      = £211.01
    profit 20% on subtotal + contingency = £464.23
    total ex VAT                         = £2,785.37
    VAT 20%                              = £557.07
    total inc VAT                        = £3,342.45
    30% deposit                          = £1,002.73
    balance                              = £2,339.72

Rule: the floor rate ALREADY includes overheads. Never add overheads
again on labour priced at the floor rate.

Rounding: totals are calculated from unrounded figures, so adding the
rounded lines shown can be 1p-3p out. That is rounding, not an error.
All money is stored and returned rounded to 2dp (round-half-up on the
final total, as the book does).
"""

from decimal import Decimal, ROUND_HALF_UP

DEFAULT_FLOOR_RATE = Decimal("52.6316")         # per hour, unrounded
# Displayed as £52.63/hour. The book calculates from the unrounded
# £52.6316 (£70,000 / 1,330 hours) — using the rounded £52.63 in the
# maths gives £2,785.33, not the book's £2,785.37, so the calculator
# keeps full precision internally and rounds only the final totals.
DEFAULT_DAY_RATE = Decimal("368.42")           # per day
DEFAULT_VAT_RATE = Decimal("20")
DEFAULT_DEPOSIT_PC = Decimal("30")

CENT = Decimal("0.01")


def _d(value, default=Decimal("0")):
    """Coerce a form value to Decimal, safely."""
    if value is None or value == "":
        return default
    try:
        return Decimal(str(value))
    except Exception:
        return default


def _round(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def gbp(value):
    """Format a number as UK pounds, e.g. £2,785.37."""
    try:
        amount = Decimal(str(value))
    except Exception:
        amount = Decimal("0")
    return f"£{amount:,.2f}"


def calculate_quote(*, materials=0, markup_pc=0, consumables=0, travel=0,
                    hours=0, floor_rate=DEFAULT_FLOOR_RATE,
                    contingency_pc=0, profit_pc=0, vat_pc=DEFAULT_VAT_RATE,
                    deposit_pc=DEFAULT_DEPOSIT_PC):
    """Price one job the Price It Right way.

    Order (from the book, Chapter 3, the 7-step quote):
    1. materials + markup
    2. + consumables + travel
    3. + labour (hours x floor rate — overheads already in the rate)
    4. = subtotal
    5. + contingency % of subtotal
    6. + profit % of (subtotal + contingency)
    7. = total ex VAT; + VAT % = total inc VAT; deposit % of inc-VAT total.
    """
    materials = _d(materials)
    markup_pc = _d(markup_pc)
    consumables = _d(consumables)
    travel = _d(travel)
    hours = _d(hours)
    floor_rate = _d(floor_rate, DEFAULT_FLOOR_RATE)
    if floor_rate == Decimal("52.63"):
        # The displayed rate is rounded; the book's maths uses £52.6316.
        floor_rate = DEFAULT_FLOOR_RATE
    contingency_pc = _d(contingency_pc)
    profit_pc = _d(profit_pc)
    vat_pc = _d(vat_pc, DEFAULT_VAT_RATE)
    deposit_pc = _d(deposit_pc, DEFAULT_DEPOSIT_PC)

    materials_total = materials * (Decimal("1") + markup_pc / Decimal("100"))
    labour = hours * floor_rate
    subtotal = materials_total + consumables + travel + labour
    contingency = subtotal * contingency_pc / Decimal("100")
    profit = (subtotal + contingency) * profit_pc / Decimal("100")
    ex_vat = subtotal + contingency + profit
    vat = ex_vat * vat_pc / Decimal("100")
    inc_vat = ex_vat + vat
    deposit = inc_vat * deposit_pc / Decimal("100")
    balance = inc_vat - deposit

    return {
        "materials_total": _round(materials_total),
        "labour": _round(labour),
        "subtotal": _round(subtotal),
        "contingency": _round(contingency),
        "profit": _round(profit),
        "ex_vat": _round(ex_vat),
        "vat": _round(vat),
        "inc_vat": _round(inc_vat),
        "deposit": _round(deposit),
        # Balance is worked out from the rounded totals, as in the book:
        # £3,342.45 - £1,002.73 = £2,339.72.
        "balance": _round(inc_vat) - _round(deposit),
        "floor_rate": _round(floor_rate),
    }


def money_totals(jobs):
    """Money tab totals for one user's jobs.

    jobs: list of dicts with keys price (inc-VAT total), status,
    due_date (YYYY-MM-DD or ''), paid_date (YYYY-MM-DD or '').
    """
    from datetime import date

    today = date.today().isoformat()
    quoted = Decimal("0")
    paid = Decimal("0")
    owed = Decimal("0")
    overdue = Decimal("0")
    this_month_paid = Decimal("0")
    month_prefix = today[:7]

    for job in jobs:
        price = _d(job.get("price"))
        status = job.get("status", "")
        quoted += price
        if status == "Paid":
            paid += price
            if (job.get("paid_date") or "").startswith(month_prefix):
                this_month_paid += price
        else:
            owed += price
            due = job.get("due_date") or ""
            if due and due < today and status in ("Quoted", "Booked", "Done"):
                overdue += price

    return {
        "quoted": _round(quoted),
        "paid": _round(paid),
        "owed": _round(owed),
        "overdue": _round(overdue),
        "this_month_paid": _round(this_month_paid),
    }


def is_overdue(job):
    from datetime import date

    today = date.today().isoformat()
    due = job.get("due_date") or ""
    return bool(due and due < today and job.get("status") in ("Quoted", "Booked", "Done"))
