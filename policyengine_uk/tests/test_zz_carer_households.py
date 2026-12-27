"""Throwaway: made-up carer households in Scotland, printed for a comparison.
Not for merging."""

import base64
import json
import lzma
import multiprocessing
from concurrent.futures import ProcessPoolExecutor

import pytest

CA = {2018: 64.60, 2019: 66.15, 2020: 67.25, 2021: 67.60, 2022: 69.70}
CA.update({2023: 76.75, 2024: 81.90, 2025: 83.30, 2026: 86.45})
HALVES = {2018: (221, 221), 2019: (226.20, 226.20), 2020: (460.20, 230.10)}
HALVES.update({2021: (231.40, 462.80), 2022: (245.70, 245.70), 2023: (270.50, 270.50)})
HALVES.update({2024: (288.60, 288.60), 2025: (293.50, 293.50), 2026: (304.65, 304.65)})
PA = {2018: 11850, 2019: 12500, 2020: 12500}
STARTER = {2018: 2000, 2019: 2049, 2020: 2085, 2021: 2097, 2022: 2162}
STARTER.update({2023: 2162, 2024: 2306, 2025: 2827, 2026: 3967})
BASIC = {2018: 12150, 2019: 12444, 2020: 12658, 2021: 12726, 2022: 13118}
BASIC.update({2023: 13118, 2024: 13991, 2025: 14921, 2026: 16956})
INTER = {2018: 31580, 2019: 30930, 2020: 30930}
UKBASIC = {2018: 34500, 2019: 37500, 2020: 37500}
NOUC = {"would_claim_uc": False}
CARER = {"age": 40, "care_hours": 40}
TENANT = {"tenure_type": "RENT_FROM_COUNCIL"}


def cases():
    out = []

    def add(name, year, people, home=None, benunit=NOUC, due=None, **meta):
        """due: the supplement by law. people[0] is the carer."""
        both = sum(HALVES[year]) if year < 2026 else 0
        out.append(
            dict(
                id=f"{name}@{year}",
                year=year,
                people=people,
                home=home or {},
                benunit=benunit,
                due=both if due is None else due,
                **meta,
            )
        )

    # T: tax at every band, private pension.
    for y in range(2018, 2027):
        a = 52 * CA[y]
        s = sum(HALVES[y]) if y < 2026 else 608.40
        pa = PA.get(y, 12570)
        start, basic, inter = STARTER[y], BASIC[y], INTER.get(y, 31092)
        t = {
            "below": pa - 700,
            "cross-pa": pa - s / 2,
            "starter": pa + 700,
            "cross-starter": pa + start - s / 2,
            "basic": pa + 8000,
            "cross-basic": pa + basic - s / 2,
            "intermediate": pa + 20000,
            "cross-intermediate": pa + inter - s / 2,
            "higher": 60000,
            "cross-100k": 100000 - s / 2,
            "taper": 112000,
            "cross-taper-end": 100000 + 2 * pa - s / 2,
            "top": 160000,
            "cross-150k": 150000 - s / 2,
        }
        if y >= 2024:
            t["cross-advanced"] = 62430 + 12570 - s / 2
            t["advanced"] = 85000
        for band, total in t.items():
            p = round(total - a, 2)
            add(f"T-{band}", y, [{**CARER, "private_pension_income": p}])

    # S: savings and dividends beside a pension.
    for y in (2018, 2021, 2023, 2024, 2025):
        a, s = 52 * CA[y], sum(HALVES[y])
        pa, ub = PA.get(y, 12570), UKBASIC.get(y, 37700)
        prof = {
            "starting-rate": (pa + 1000, 6000, 0),
            "low": (20000, 1500, 4000),
            "cross-uk-higher": (pa + ub - 5000 - s / 2, 2000, 3000),
            "higher": (45000, 8000, 10000),
            "cross-100k": (70000 - s / 2, 10000, 20000),
            "unused-pa": (8000, 9000, 8000),
            "additional": (100000, 20000, 40000),
        }
        for k, (n, i, d) in prof.items():
            person = {
                **CARER,
                "private_pension_income": round(n - a, 2),
                "savings_interest_income": i,
                "dividend_income": d,
            }
            add(f"S-{k}", y, [person])

    # H: High Income Child Benefit Charge.
    for y in (2019, 2021, 2023, 2024, 2025):
        a, s = 52 * CA[y], sum(HALVES[y])
        low, width = (50000, 10000) if y < 2024 else (60000, 20000)
        kids = [{"age": 9}, {"age": 6}, {"age": 3}]

        def pen(total):
            return {**CARER, "private_pension_income": round(total - a, 2)}

        add("H-start", y, [pen(low - s / 2), kids[0]])
        add("H-inside", y, [pen(low + 4030), *kids[:2]])
        add("H-end", y, [pen(low + width - s / 2), *kids])
        add("H-under", y, [pen(low - 2000), *kids[:2]])
        other = {"age": 42, "care_hours": 0}
        add(
            "H-partner-higher",
            y,
            [
                pen(low + 1000),
                {**other, "private_pension_income": low + 5030},
                *kids[:2],
            ],
        )
        add(
            "H-liability-moves",
            y,
            [
                pen(low + 5000),
                {**other, "private_pension_income": low + 5100},
                *kids[:2],
            ],
        )

    # M: Marriage Allowance.
    for y in (2019, 2021, 2024, 2025):
        a, s = 52 * CA[y], sum(HALVES[y])
        pa = PA.get(y, 12570)
        spouse = {"age": 42, "care_hours": 0, "private_pension_income": 24000}
        for k, total in {"all-spare": pa - 2500, "part": pa - 1000, "none": pa}.items():
            carer = {**CARER, "private_pension_income": round(total - a, 2)}
            add(f"M-{k}", y, [carer, spouse])

    # P: over State Pension age. State Pension of £45 a week.
    old = {"age": 68, "gender": "MALE", "care_hours": 40, "state_pension": 45 * 52}
    for y in (2019, 2021, 2023, 2024, 2025):
        t = {**TENANT, "rent": 6500, "council_tax": 1300}
        add("P-gc", y, [{**old, "private_pension_income": 3000}])
        add("P-gc-taxed", y, [{**old, "private_pension_income": 8900}])
        add("P-gc-tenant", y, [{**old, "private_pension_income": 3000}], t)
        add("P-hb", y, [{**old, "private_pension_income": 13000}], t)
        add("P-hb-over", y, [{**old, "private_pension_income": 24000}], t)
        add("P-sc", y, [{**old, "age": 82, "private_pension_income": 8000}])
        add(
            "P-couple",
            y,
            [
                {**old, "private_pension_income": 6000},
                {
                    "age": 70,
                    "gender": "FEMALE",
                    "care_hours": 0,
                    "state_pension": 9000,
                    "private_pension_income": 7000,
                },
            ],
            t,
        )
    for y, k in ((2024, "x"), (2025, "x")):
        p = 35000 - sum(HALVES[y]) / 2 - 52 * CA[y]
        add(
            "P-winter-charge",
            y,
            [{**old, "private_pension_income": round(p, 2)}],
        )

    # U: Universal Credit.
    for y in (2019, 2021, 2023, 2024, 2025):
        rent = {**TENANT, "rent": 6500, "council_tax": 1300}
        kids = [{"age": 9}, {"age": 6}]
        work = {**CARER, "employment_income": 6000, "weekly_hours": 10}
        add("U-alone", y, [{**CARER, "private_pension_income": 0}], benunit={})
        add("U-tenant", y, [{**CARER, "private_pension_income": 0}], rent, {})
        add("U-lone-parent", y, [work, *kids], rent, {})
        add(
            "U-lone-parent-pension",
            y,
            [{**work, "private_pension_income": 4000}, *kids],
            rent,
            {},
        )
        add(
            "U-couple",
            y,
            [
                CARER,
                {
                    "age": 42,
                    "care_hours": 0,
                    "employment_income": 14000,
                    "weekly_hours": 35,
                },
                *kids,
            ],
            rent,
            {},
        )

    # L: Housing Benefit, Income Support and Scottish council tax reduction.
    for y in (2019, 2021, 2023, 2024, 2025):
        rent = {**TENANT, "rent": 7000, "council_tax": 1300}
        add("L-alone", y, [CARER], rent)
        add(
            "L-wage",
            y,
            [{**CARER, "employment_income": 6000, "weekly_hours": 10}],
            rent,
        )
        add("L-pension", y, [{**CARER, "private_pension_income": 6000}], rent)
        add("L-pension-taxed", y, [{**CARER, "private_pension_income": 10500}], rent)
        add(
            "L-wage-pension",
            y,
            [
                {
                    **CARER,
                    "employment_income": 5000,
                    "weekly_hours": 10,
                    "private_pension_income": 6500,
                }
            ],
            rent,
        )

    # C: Carer's Allowance and then Carer Support Payment. Amounts entered.
    def award(y, ca, csp, bal=None, **more):
        r = CA[y] if bal is None else bal
        person = {
            **CARER,
            "care_hours": 0,
            "carers_allowance": round(ca * r, 2),
            "carer_support_payment": round(csp * r, 2),
            **more,
        }
        return [person]

    h = HALVES
    add("C-46-6", 2023, award(2023, 46, 6), due=541)
    add("C-0-19", 2023, award(2023, 0, 19), due=0)
    add("C-30-22", 2023, award(2023, 32, 20), due=541)
    add("C-30-22", 2024, award(2024, 30, 22), due=577.20)
    add("C-1-51", 2024, award(2024, 1, 51), due=577.20)
    add("C-0-40-from-July", 2024, award(2024, 0, 40), due=288.60)
    add("C-10-0-ends-June", 2024, award(2024, 10, 0), due=288.60)
    add("C-14-gap-14", 2024, award(2024, 14, 14), due=288.60)
    add("C-8-44", 2025, award(2025, 8, 44), due=587)
    add("C-20-0-ends-August", 2025, award(2025, 20, 0), due=293.50)
    add("C-0-20-from-Nov", 2025, award(2025, 0, 20), due=0)
    for y, (x, z), d in ((2023, (46, 6), 541), (2024, (30, 22), 577.2)):
        more = {"private_pension_income": 20000}
        add("C-taxed", y, award(y, x, z, **more), due=d)
        more = {"age": 68, "gender": "MALE", "state_pension": 60 * 52}
        add("C-pension", y, award(y, x, z, CA[y] - 60, **more), due=d)

    # E: awards beside the tests for the whole year and for 26 weeks.
    def entered(y, amount, benefit=None, **more):
        benefit = benefit or (
            "carers_allowance" if y < 2024 else "carer_support_payment"
        )
        base = {**CARER, "care_hours": 0, "carers_allowance": 0}
        base["carer_support_payment"] = 0
        return [{**base, benefit: round(amount, 2), **more}]

    add("E-51-weeks", 2025, entered(2025, 51 * 83.30), due=587)
    add("E-51-weeks", 2022, entered(2022, 51 * 69.70), due=491.40)
    for y in (2019, 2020, 2021, 2022, 2023, 2024, 2025):
        mixed = CA[y - 1] + 51 * CA[y]
        add("E-1-old-51-new", y, entered(y, mixed), due=sum(h[y]))
    add("E-2-old-50-new", 2024, entered(2024, 2 * 76.75 + 50 * 81.90), due=577.20)
    for y in (2020, 2021, 2025):
        r = CA[y]
        add("E-26-weeks-Oct", y, entered(y, 26 * r), due=h[y][1])
        add("E-27-weeks-Oct", y, entered(y, 27 * r), due=h[y][1])
        add("E-27-weeks-Apr", y, entered(y, 27 * r), due=h[y][0])
        add("E-25-weeks-neither", y, entered(y, 25 * r), due=0)
        add("E-29-weeks-both", y, entered(y, 29 * r), due=sum(h[y]))
    pens = {"age": 68, "gender": "MALE"}
    for sp, weeks, due in (
        (83.20, 52, 587),
        (83.20, 42, 293.5),
        (83.20, 43, 587),
        (83.20, 41, 293.5),
        (83.28, 52, 587),
        (83.28, 20, 0),
        (83.28, 3, 0),
        (83.28, 1, 0),
        (83.27, 20, 0),
        (83.27, 18, 0),
        (83.26, 27, 293.5),
        (83.26, 24, 0),
        (81.40, 51, 587),
        (81.00, 51, 587),
        (23.30, 52, 587),
        (23.30, 51, 587),
    ):
        amount = weeks * (83.30 - sp)
        more = {**pens, "state_pension": round(sp * 52, 2)}
        add(f"E-sp{sp}-{weeks}wk", 2025, entered(2025, amount, **more), due=due)
    # State Pension uprated a week after the year starts.
    for sp0, sp1 in ((54.50, 60.0), (68.12, 75.0)):
        amount = 76.75 * 51 - sp1 * 51 + 69.70 - sp0
        more = {**pens, "state_pension": round(sp0 + 51 * sp1, 2)}
        add(f"E-uprated-{sp1}", 2023, entered(2023, amount, **more), due=541)
    add(
        "E-April-only-taper-end",
        2021,
        entered(2021, 27 * 67.60, private_pension_income=125140 - 27 * 67.60 - 231.4),
        due=231.40,
    )

    # Y: 2026-27.
    r = 86.45
    aged = {"age": 90, "gender": "MALE", "care_hours": 0, "state_pension": 0}
    aged["carer_support_payment"] = 0
    home = {**TENANT, "rent": 6500, "council_tax": 1300}
    full = {**aged, "carers_allowance": 52 * r}
    add("Y-saved", 2026, [{**full, "private_pension_income": 0}], due=609.30)
    for p in (5000, 8000, 12000, 22000, 45000, 96000):
        add(
            f"Y-saved-pension-{p}",
            2026,
            [{**full, "private_pension_income": p}],
            home,
            due=609.30,
        )
    sp40 = {**full, "state_pension": 40 * 52, "carers_allowance": 46.45 * 52}
    add(
        "Y-saved-sp40",
        2026,
        [{**sp40, "private_pension_income": 6000}],
        home,
        due=609.30,
    )
    for w, due in ((1, 0), (2, 304.65), (10, 304.65), (27, 304.65), (28, 609.30)):
        part = {**aged, "carers_allowance": w * r, "private_pension_income": 12000}
        add(f"Y-saved-{w}-weeks", 2026, [part], due=due)
    run_on = {**CARER, "care_hours": 0, "carer_support_payment": round(4 * r, 2)}
    run_on["scottish_carer_supplement"] = 0
    add(
        "Y-run-on-entered",
        2026,
        [{**run_on, "carers_allowance_supplement": 304.65}],
        due=304.65,
    )
    add("Y-carer", 2026, [{**CARER, "private_pension_income": 0}], due=0)
    old26 = {**old, "private_pension_income": 13000}
    add("Y-weekly-hb", 2026, [old26], home, due=0)
    add(
        "Y-weekly-hb-low",
        2026,
        [{**old26, "private_pension_income": 11000}],
        home,
        due=0,
    )
    add("Y-weekly-gc-taxed", 2026, [{**old26, "private_pension_income": 8900}], due=0)
    worker = {**CARER, "employment_income": 6000, "weekly_hours": 10}
    add("Y-weekly-uc", 2026, [worker, {"age": 9}, {"age": 6}], home, {}, due=0)
    add(
        "Y-weekly-legacy",
        2026,
        [{**CARER, "private_pension_income": 10500}],
        home,
        due=0,
    )
    add(
        "Y-weekly-legacy-work",
        2026,
        [{**worker, "private_pension_income": 8000}],
        home,
        due=0,
    )

    # N: the carer lives with a parent who gets Housing Benefit.
    parent = {"age": 80, "gender": "FEMALE", "care_hours": 0, "state_pension": 9000}
    for wage in (7000, 8600, 9000):
        carer = {
            **CARER,
            "employment_income": wage,
            "weekly_hours": 16,
            "state_pension": 0,
        }
        add(
            f"N-non-dependant-{wage}",
            2025,
            [carer, parent],
            {**TENANT, "rent": 6500, "council_tax": 1300},
            families=[[0], [1]],
        )

    # W: the same homes with nothing entered for the supplement and with zero.
    for y in range(2018, 2026):
        for k, more in (("nil", {}), ("tax", {"private_pension_income": 20000})):
            person = {**CARER, "private_pension_income": 0, **more}
            add(f"W-{k}-paid", y, [person])
            add(f"W-{k}-zero", y, [{**person, "carers_allowance_supplement": 0}], due=0)
    person = {**full, "private_pension_income": 20000}
    add("W-tax-paid", 2026, [person], due=609.30)
    add("W-tax-zero", 2026, [{**person, "carers_allowance_supplement": 0}], due=0)
    # Outside Scotland.
    for y in (2021, 2025):
        for c in ("ENGLAND", "WALES", "NORTHERN_IRELAND"):
            person = {**CARER, "private_pension_income": 15000}
            add(f"X-{c}", y, [person], {"country": c}, due=0)
    return out


TOTALS = [
    "household_net_income",
    "household_benefits",
    "household_tax",
    "hbai_household_net_income",
    "hbai_benefits",
    "pre_budget_change_household_net_income",
    "pre_budget_change_household_benefits",
    "gov_spending",
    "gov_tax",
    "carers_allowance_supplement",
    "social_security_income",
    "personal_allowance",
    "housing_benefit_applicable_income",
    "pension_credit_income",
    "council_tax_reduction_applicable_income",
    "uc_unearned_income",
    "uc_earned_income",
]


def more():
    """A second set of homes."""
    out = []

    def add(name, year, people, home=None, benunit=NOUC, due=None, **meta):
        both = sum(HALVES[year]) if year < 2026 else 0
        due = both if due is None else due
        c = dict(id=f"{name}@{year}", year=year, people=people, home=home or {})
        out.append({**c, "benunit": benunit, "due": due, **meta})

    rent = {**TENANT, "rent": 7000, "council_tax": 1300}
    claims = {"housing_benefit_reported": 1}
    work = {"employment_income": 6000, "weekly_hours": 10}
    for y in range(2018, 2026):
        add("L2-alone", y, [{**CARER, **claims, "income_support_reported": 1}], rent)
        add("L2-wage", y, [{**CARER, **claims, **work}], rent)
        add(
            "L2-pension", y, [{**CARER, **claims, "private_pension_income": 6000}], rent
        )
        add(
            "L2-pension-taxed",
            y,
            [{**CARER, **claims, "private_pension_income": 10500}],
            rent,
        )
        add(
            "L2-wage-pension",
            y,
            [{**CARER, **claims, **work, "private_pension_income": 5500}],
            rent,
        )
        kids = [{"age": 13}, {"age": 11}]
        credits = {"working_tax_credit_reported": 1, "child_tax_credit_reported": 1}
        if y < 2025:
            parent = {**CARER, **credits, "employment_income": 6000, "weekly_hours": 16}
            add("K-credits", y, [{**parent, "private_pension_income": 0}, *kids])
            add(
                "K-credits-taxed",
                y,
                [{**parent, "private_pension_income": 9000}, *kids],
            )
    old = {"age": 82, "gender": "MALE", "care_hours": 40, "state_pension": 45 * 52}
    for y in (2018, 2020, 2022):
        t = {**TENANT, "rent": 6500, "council_tax": 1300}
        for p in (3000, 8900, 13000):
            add(f"P2-{p}", y, [{**old, "private_pension_income": p}], t)
        a, s = 52 * CA[y], sum(HALVES[y])
        for k, total in (
            ("start", 50000 - s / 2),
            ("inside", 54030),
            ("end", 60000 - s / 2),
        ):
            person = {**CARER, "private_pension_income": round(total - a, 2)}
            add(f"H2-{k}", y, [person, {"age": 9}, {"age": 6}])
        carer = {**CARER, **work}
        add("U2-lone-parent", y, [carer, {"age": 9}, {"age": 6}], t, {})
    # Two carers who look after different people.
    for y in (2021, 2025):
        two = {**CARER, "private_pension_income": 12000}
        both = 2 * sum(HALVES[y])
        add("D-couple", y, [two, {**two, "age": 43}], due=both / 2, two=True)

    # Weekly balances of a few pence, in a true part-year award.
    def tiny(y, bal, weeks, due, tag="", **extra):
        person = {**CARER, "care_hours": 0, "age": 72, "gender": "MALE"}
        person["state_pension"] = round(52 * (CA[y] - bal), 2)
        person["carers_allowance"] = person["carer_support_payment"] = 0
        k = "carers_allowance" if y < 2024 else "carer_support_payment"
        person[k] = round(weeks * bal, 2)
        add(f"Z-{round(100 * bal)}p-{weeks}wk{tag}", y, [{**person, **extra}], due=due)

    for y in range(2018, 2026):
        tiny(y, 0.02, 20, 0)
        tiny(y, 0.02, 52, sum(HALVES[y]))
        tiny(y, 0.90, 51, sum(HALVES[y]))
    for y in (2020, 2021, 2025):
        tiny(y, 0.03, 27, HALVES[y][0], "-Apr")
        tiny(y, 0.03, 27, HALVES[y][1], "-Oct")
        tiny(y, 0.05, 20, 0)
    tiny(2025, 0.02, 20, 0, "-taxed", private_pension_income=20000)
    # 2021-22: an award from 5 April to 10 October, with Child Benefit.
    for total in (50150, 53170, 55290, 57410):
        a = 27 * 67.60
        person = {**CARER, "care_hours": 0, "carers_allowance": round(a, 2)}
        person["private_pension_income"] = round(total - a, 2)
        add(
            f"H3-April-only-{total}", 2021, [person, {"age": 9}, {"age": 6}], due=231.40
        )
    # 2026-27 and 2027-28.
    r = 86.45
    none = {"gender": "MALE", "care_hours": 0, "state_pension": 0}
    none["carer_support_payment"] = 0
    t = {**TENANT, "rent": 6500, "council_tax": 1300}
    saved = {**none, "age": 90, "private_pension_income": 0}
    add("Y2-saved-1-week", 2026, [{**saved, "carers_allowance": r}], due=0)
    add("Y2-saved-1-week-tenant", 2026, [{**saved, "carers_allowance": r}], t, due=0)
    mover = {**none, "age": 45, "private_pension_income": 9000}
    add("Y2-mover-10-weeks", 2026, [{**mover, "carers_allowance": 10 * r}], due=0)
    both = {**mover, "carers_allowance": 10 * r, "carer_support_payment": 42 * r}
    add("Y2-mover-still-caring", 2026, [both], due=0)
    part = {**mover, "carers_allowance": 0, "carer_support_payment": 20 * r}
    add("Y2-support-20-weeks", 2026, [part], due=0)
    add("Y2-carer", 2027, [{**CARER, "private_pension_income": 20000}], due=0)
    # Entered for 2025-26 only, worked out for 2026-27.
    support = {
        "carer_support_payment": {2025: 52 * 83.30},
        "private_pension_income": 9000,
    }
    add("Y2-entered-2025", 2026, [{"age": 45, "care_hours": 40, **support}], due=0)
    given = {"carers_allowance_supplement": {2025: 587}, "private_pension_income": 9000}
    add("Y2-supplement-2025", 2026, [{"age": 45, "care_hours": 40, **given}], due=0)
    given = {"carers_allowance": {2025: 52 * 83.30}, "private_pension_income": 9000}
    add("Y2-saved-entered-2025", 2026, [{**none, "age": 90, **given}], due=609.30)
    return out


def third():
    """Homes that the first two sets left open."""
    out = []

    def add(name, year, people, home=None, benunit=NOUC, due=0, **meta):
        c = dict(id=f"{name}@{year}", year=year, people=people, home=home or {})
        out.append({**c, "benunit": benunit, "due": due, **meta})

    # Two partners, each with an award for a different person.
    for y, k in ((2021, "carers_allowance"), (2025, "carer_support_payment")):
        zero = {"carers_allowance": 0, "carer_support_payment": 0, "care_hours": 0}
        one = {**zero, "age": 40, k: 52 * CA[y], "private_pension_income": 12000}
        add(
            "D3-two-awards",
            y,
            [one, {**one, "age": 43}],
            due=2 * sum(HALVES[y]),
            two=True,
        )
        # The same benefit for 20 weeks at the end of the year, after 29 weeks
        # of contributory ESA at the assessment rate.
    esa = {2021: 74.70, 2022: 77.00, 2024: 90.50, 2025: 92.05}
    for y, rate in esa.items():
        k = "carers_allowance" if y < 2024 else "carer_support_payment"
        base = {"age": 45, "care_hours": 0, "carers_allowance": 0}
        base["carer_support_payment"] = 0
        weeks = round(32 * CA[y] / rate)
        after = {**base, k: round(20 * CA[y], 2), "esa_contrib": round(weeks * rate, 2)}
        add(f"F-esa-{weeks}-then-20", y, [after])
        add(f"F-esa-{weeks}-steady", y, [after], due=sum(HALVES[y]))
        add(
            "F-esa-10-then-42",
            y,
            [{**after, k: 42 * CA[y], "esa_contrib": 10 * rate}],
            due=HALVES[y][1],
        )
        # State Pension starts in the last weeks of the year.
        sp = {"age": 66, "gender": "MALE", "state_pension": 8 * 179.60}
        paid = {**base, **sp, k: 44 * CA[y]}
        add("F-pension-in-February", y, [paid], due=sum(HALVES[y]))
    # Council tax reduction, Housing Benefit and tax all moving at once.
    claims = {"housing_benefit_reported": 1, "council_tax_benefit_reported": 1}
    rent = {**TENANT, "rent": 7000, "council_tax": 1300}
    for y in range(2018, 2026):
        for p in (6000, 7500, 9000):
            person = {**CARER, **claims, "private_pension_income": p}
            add(f"L3-pension-{p}", y, [person], rent, due=sum(HALVES[y]))
    # A mover in the years before, and a saved award in the next year.
    base = {"care_hours": 0, "gender": "MALE", "carer_support_payment": 0}
    for age, tag, due in ((45, "mover", 0), (91, "saved", 630.60)):
        for w in (1, 10, 52):
            person = {
                **base,
                "age": age,
                "state_pension": 0,
                "carers_allowance": w * 89.50,
            }
            add(f"Y3-{tag}-{w}wk", 2027, [person], due={1: 0, 10: due / 2, 52: due}[w])
    # The saved award with a pension of a few pounds less than the rate.
    for sp in (60.0, 84.75, 86.40):
        person = {**base, "age": 90, "state_pension": round(52 * sp, 2)}
        person["carers_allowance"] = round(52 * (86.45 - sp), 2)
        person["private_pension_income"] = 16000
        add(f"Y3-saved-sp{sp}", 2026, [person], due=609.30)
    return out


def situation(batch, known):
    people, units, homes = {}, {}, {}
    for i, c in enumerate(batch):
        y = c["year"]
        names = [f"p{i}_{j}" for j in range(len(c["people"]))]
        for n, p in zip(names, c["people"]):
            people[n] = {
                k: v if isinstance(v, dict) else {y: v}
                for k, v in p.items()
                if k in known
            }
        for f, m in enumerate(c.get("families") or [list(range(len(names)))]):
            units[f"b{i}_{f}"] = {
                "members": [names[j] for j in m],
                **{k: {y: v} for k, v in c["benunit"].items()},
            }
        homes[f"h{i}"] = {
            "members": names,
            **{k: {y: v} for k, v in {"country": "SCOTLAND", **c["home"]}.items()},
        }
    return {"people": people, "benunits": units, "households": homes}


def signature(c):
    return json.dumps(
        [
            c["year"],
            [sorted(p) for p in c["people"]],
            sorted(c["benunit"]),
            sorted(c["home"]),
            c.get("families"),
        ]
    )


def work(batch):
    import numpy as np
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    from policyengine_uk.variables.gov.hmrc.household_tax import HOUSEHOLD_TAX_VARIABLES
    from policyengine_uk.variables.household.income.household_benefits import (
        HOUSEHOLD_BENEFIT_VARIABLES,
    )

    known = system.variables
    names = [
        v
        for v in [*TOTALS, *HOUSEHOLD_BENEFIT_VARIABLES, *HOUSEHOLD_TAX_VARIABLES]
        if v in known
    ]
    y = batch[0]["year"]
    res = {c["id"]: {} for c in batch}
    try:
        sim = Simulation(situation=situation(batch, known))
        for v in dict.fromkeys(names):
            try:
                x = np.asarray(sim.calculate(v, y, map_to="household"), dtype=float)
            except Exception as e:
                res[batch[0]["id"]]["!" + v] = repr(e)[:80]
                continue
            for c, z in zip(batch, x):
                if abs(z) > 0.004:
                    res[c["id"]][v] = round(float(z), 2)
    except Exception as e:
        for c in batch:
            res[c["id"]]["!"] = repr(e)[:200]
    return res


def groups(alone=False, source=None):
    g = {}
    for c in (source or cases)():
        g.setdefault(c["id"] if alone else signature(c), []).append(c)
    return list(g.values())


def show(res):
    keys = sorted({k for r in res.values() for k in r})
    ix = {k: i for i, k in enumerate(keys)}
    data = [keys, {i: [[ix[k], v] for k, v in r.items()] for i, r in res.items()}]
    raw = lzma.compress(json.dumps(data, separators=(",", ":")).encode(), preset=9)
    text = base64.b64encode(raw).decode()
    lines = [text[i : i + 390] for i in range(0, len(text), 390)]
    pytest.fail(f"PAYLOAD {len(lines)}\n" + "\n".join(lines), pytrace=False)


def run(batches):
    res = {}
    ctx = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(4, mp_context=ctx) as pool:
        for r in pool.map(work, batches):
            res.update(r)
    return res


def half(k):
    return [b for i, b in enumerate(groups()) if i % 2 == k]


def test_first_half():
    show(run(half(0)))


def test_second_half():
    show(run(half(1)))


def test_more():
    show(run(groups(source=more)))


def test_third():
    show(run(groups(source=third)))


def test_alone():
    some = [b for i, b in enumerate(groups(alone=True)) if i % 11 == 0]
    show(run(some))
