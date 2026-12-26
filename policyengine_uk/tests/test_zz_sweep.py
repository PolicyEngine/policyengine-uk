"""Throwaway: one or two sons beside an owner or tenant of 72, compared with main."""

import hashlib
from itertools import combinations_with_replacement, product

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

COST = "pension_credit_eligible_housing_costs"
FULL = "is_in_full_time_education"
W = 52
BANDS = {
    2016: "0:14.65 133:33.65 195:46.20 253:75.60 338:86.10 420:94.50",
    2020: "0:15.85 149:36.45 217:50.05 283:81.90 377:93.25 469:102.35",
    2023: "0:18.10 162:41.60 236:57.10 308:93.40 410:106.35 511:116.75",
    2026: "0:20.40 192:46.85 279:64.35 365:105.20 485:119.85 605:131.45",
}
# Standard minimum guarantee and Savings Credit threshold, single, a week.
RATES = {2016: (155.60, 133.82), 2020: (173.75, 150.47), 2023: (201.05, 174.49), 2026: (238, 208.07)}
STATES = list(product(("NOT_IN_EDUCATION", "POST_SECONDARY", "TERTIARY"), (None, True, False)))
ONE = list(product((0, 5000, 10400, 15000, 20000, 31200, 45000, 60000), (0, 10, 15.5, 16, 35, 48)))
TWO = list(product((0, 10400, 20000, 31200, 60000), (0, 15.5, 16, 48)))
NAMES = (
    "additional_minimum_guarantee minimum_guarantee guarantee_credit savings_credit "
    "pension_credit housing_benefit housing_benefit_non_dep_deductions "
    "household_benefits_individual_non_dep_deduction council_tax_reduction universal_credit "
    "income_support esa_income child_benefit winter_fuel_payment income_tax "
    "household_benefits household_tax household_net_income"
).split()


def homes(year, entered):
    """Homes where nobody has an entry, or where somebody has one."""
    level = (RATES[year][0] - 38) * W
    for kind, pension in [("owner", 10400), ("owner", level), ("tenant", level)]:
        if (kind, pension) == ("owner", level) and abs(level - 10400) < 1:
            pension = 10920
        for sons, grid in [((s,), ONE) for s in STATES] + [
            (p, TWO) for p in combinations_with_replacement(STATES, 2)
        ]:
            if any(e is not None for _, e in sons) == entered:
                for pay, hours in grid:
                    yield kind, pension, sons, pay, hours


def build(table, year, region, cost):
    people, units, flats = {}, {}, {}
    y = lambda **k: {n: {year: v} for n, v in k.items()}
    for i, (kind, pension, sons, pay, hours) in enumerate(table):
        people[f"o{i}"] = y(age=72, state_pension=pension, is_household_head=True)
        units[f"o{i}"] = {"members": [f"o{i}"], **y(claims_all_entitled_benefits=True)}
        if cost:
            units[f"o{i}"][COST] = {year: cost * W}
        members = [f"o{i}"]
        for j, (course, entry) in enumerate(sons):
            name = f"s{i}_{j}"
            people[name] = y(age=39, employment_income=pay, weekly_hours=hours, current_education=course)
            if entry is not None:
                people[name][FULL] = {year: entry}
            units[name] = {"members": [name], **y(claims_all_entitled_benefits=False, would_claim_uc=False)}
            members.append(name)
        rent = 150 * W if kind == "tenant" else 0
        tenure = "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"
        flats[f"f{i}"] = {"members": members, **y(region=region, tenure_type=tenure, rent=rent, council_tax=1500)}
    return Simulation(situation={"people": people, "benunits": units, "households": flats})


def results(sim, year, first):
    v = lambda n: np.asarray(sim.calculate(n, year)).astype(float)
    return {
        "pc": v("pension_credit")[first],
        "gc": v("guarantee_credit")[first],
        "hb": v("housing_benefit")[first],
        "ctr": v("council_tax_reduction"),
        "net": v("household_net_income"),
    }


def digest(*arrays):
    return hashlib.sha256(b"".join(np.asarray(a).tobytes() for a in arrays)).hexdigest()[:10]


def deduction(year, pay, hours):
    bands = [b.split(":") for b in BANDS[year].split()]
    return max(float(d) for limit, d in bands if limit == "0" or (hours >= 16 and pay / W >= float(limit)))


def law(year, home, cost):
    """Pension Credit a year from SI 2002/1792, worked by hand."""
    kind, pension, sons, pay, hours = home
    each = deduction(year, pay, hours)
    # A tenant's Housing Benefit bears the deduction: paragraph 14(7)(dd).
    bears = [kind == "owner" and not (e if e is not None else c != "NOT_IN_EDUCATION") for c, e in sons]
    standard, threshold = RATES[year]
    income = pension / W
    applicable = standard + max(0, cost - each * sum(bears))
    savings = 0
    if year < 2023 and income > threshold:
        savings = max(0, 0.6 * min(income - threshold, standard - threshold) - 0.4 * max(0, income - applicable))
    return W * (max(0, applicable - income) + savings)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("year", list(BANDS))
def test_sweep(year, region):
    lines, text = [], []
    count = dict.fromkeys(
        "homes far_pc far_net below net_below hb had_gc_ctr ctr_up ctr_down net_other hand0 "
        "owner_unmixed owner_mixed mixed mixed_as_main above tenant_off tenant_above".split(), 0)
    lowest = 0
    for entered in (False, True):
        table = list(homes(year, entered))
        first = np.cumsum([0] + [1 + len(h[2]) for h in table])[:-1]
        sim = build(table, year, region, 0)
        main = results(sim, year, first)
        raw = [np.asarray(sim.calculate(n, year)) for n in NAMES]
        text.append(f"{len(table)}:{digest(*raw)}:PC{(main['pc'] > 0).sum()}:HB{(main['hb'] > 0).sum()}:CTR{(main['ctr'] > 0).sum()}")
        if COST not in sim.tax_benefit_system.variables:
            continue
        owner = np.array([h[0] == "owner" for h in table])
        # One son with an entry and the other, on a course, without.
        mixed = np.array([
            len(h[2]) == 2 and any(e is not None for _, e in h[2])
            and any(e is None and c != "NOT_IN_EDUCATION" for c, e in h[2]) for h in table
        ])
        hand = np.array([law(year, h, 0) for h in table])
        for cost in (40, 300):
            new = results(build(table, year, region, cost), year, first)
            right = np.array([law(year, h, cost) for h in table])
            off = abs(new["pc"] - right) > 0.02
            moved = {k: new[k] - main[k] for k in new}
            parts = moved["hb"] + moved["ctr"]
            gain = right - main["pc"] + parts
            above = new["pc"] > right + 0.02
            for name, which in dict(
                homes=owner | ~owner,
                far_pc=abs(new["pc"] - right) > abs(main["pc"] - right) + 0.02,
                far_net=abs(moved["net"] - gain) > abs(gain) + 0.05,
                below=moved["pc"] < 0,
                net_below=moved["net"] < -0.005,
                hb=moved["hb"] != 0,
                had_gc_ctr=(moved["ctr"] != 0) & (main["gc"] > 0),
                ctr_up=moved["ctr"] > 0,
                ctr_down=moved["ctr"] < 0,
                net_other=abs(moved["net"] - moved["pc"] - parts) > 0.05,
                hand0=abs(hand - main["pc"]) > 0.02,
                owner_unmixed=off & owner & ~mixed,
                owner_mixed=off & owner & mixed,
                mixed=owner & mixed,
                mixed_as_main=mixed & owner & (moved["pc"] == 0),
                above=above & owner,
                tenant_off=off & ~owner,
                tenant_above=above & ~owner,
            ).items():
                count[name] += int(which.sum())
            lowest = min(lowest, moved["ctr"].min())
            text.append(f"{cost}={digest(new['pc'][~mixed], new['net'][~mixed], new['ctr'][~mixed])}/{digest(new['pc'][mixed], new['net'][mixed], new['ctr'][mixed])}")
    lines.append(f"{year} {region} NOCOST+COST " + " ".join(text))
    if len(text) > 2:
        lines.append(f"{year} {region} " + " ".join(f"{k} {v}" for k, v in count.items()) + f" ctr_min {lowest:.2f}")
    if region == "LONDON" and year == 2026:
        for sons in [(("TERTIARY", False),), (("POST_SECONDARY", False),), (("TERTIARY", True),), (("NOT_IN_EDUCATION", None),), (("TERTIARY", None),), (("TERTIARY", True), ("TERTIARY", None)), (("TERTIARY", False), ("TERTIARY", None))]:
            home = ("owner", 10400, sons, 31200, 35)
            costs = [0] + ([40, 150] if COST in sim.tax_benefit_system.variables else [])
            got = [f"{results(build([home], year, region, c), year, [0])['pc'][0] / W:.2f}" for c in costs]
            lines.append(f"  HOME {sons} costs {costs}: {got} law {[round(law(year, home, c) / W, 2) for c in costs]}")
    raise AssertionError("\n".join(lines))
