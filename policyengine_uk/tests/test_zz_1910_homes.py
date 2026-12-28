"""Throwaway: made-up homes against sums by hand. Fails on purpose to print."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

NATIONS = ["NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
RENTS = [4_160.0, 7_800.0]
YEARS = [2025, 2026, 2027, 2030]
P = "gov.dwp.housing_benefit.working_age_awards_payable"
U = "gov.dwp.universal_credit."
H = "gov.dwp.housing_benefit.allowances."
SPAN = "2027-04-01.2031-12-31"
# The 2026-27 rates held for later years, whose rates are not yet made:
# SI 2026/113 (Universal Credit) and SI 2006/213 Sch 3 (Housing Benefit).
RATES = {
    U + "standard_allowance.amount.SINGLE_YOUNG": 338.58,
    U + "standard_allowance.amount.SINGLE_OLD": 424.90,
    U + "standard_allowance.amount.COUPLE_OLD": 666.97,
    U + "elements.child.amount": 303.94,
    U + "means_test.work_allowance.with_housing": 427,
    H + "single.older": 95.55,
    H + "single.younger": 75.65,
    H + "couple.older": 150.15,
    H + "lone_parent.older": 95.55,
}


def money(x):
    return round(float(x), 2)


def hand(size, young, kids, earn, other, rent, capital=0.0):
    """Housing Benefit and Universal Credit for a full year, by hand."""
    allowance = {1: 75.65 if young else 95.55, 2: 150.15}[size] + 87.88 * kids
    disregard = 25 if (kids and size == 1) else {1: 5, 2: 10}[size]
    tariff = max(0, capital - 6_000) // 250 + (max(0, capital - 6_000) % 250 > 0)
    income = max(0, earn / 52 - disregard) + other / 52 + tariff
    hb = max(0, rent / 52 - 0.65 * max(0, income - allowance)) * 52
    standard = {1: 338.58 if young else 424.90, 2: 666.97}[size]
    work = 427 if kids else 0
    uc = max(
        0,
        standard
        + 303.94 * kids
        + rent / 12
        - 0.55 * max(0, earn / 12 - work)
        - other / 12
        - 4.35 * tariff,
    )
    if capital > 16_000:
        hb = uc = 0
    return hb, uc * 12


FAMILIES = [
    # ages, adults, earnings, other income
    ((40,), 1, 0, 0),
    ((40,), 1, 6_000, 0),
    ((40,), 1, 12_000, 0),
    ((58,), 1, 0, 4_000),
    ((58,), 1, 0, 8_000),
    ((58,), 1, 0, 10_500),
    ((22,), 1, 0, 0),
    ((22,), 1, 6_000, 0),
    ((40, 38), 2, 0, 0),
    ((40, 38), 2, 12_000, 0),
    ((60, 58), 2, 0, 8_000),
    ((60, 58), 2, 0, 12_000),
    ((30, 7), 1, 0, 0),
    ((30, 7), 1, 6_000, 0),
    ((40, 38, 6), 2, 0, 0),
    ((40, 38, 6), 2, 6_000, 0),
]


def homes():
    out = []

    def add(kind, ages, nation, rent, law, unit=None, people=None, **more):
        out.append(
            dict(
                kind=kind,
                ages=ages,
                nation=nation,
                rent=rent,
                law=law,
                unit=unit or {},
                people=people or {},
                **more,
            )
        )

    for nation in NATIONS:
        for rent in RENTS:
            for ages, adults, earn, other in FAMILIES:
                kids = len(ages) - adults
                full = hand(adults, ages[0] < 25, kids, earn, other, rent)
                base = dict(earn=earn, other=other, adults=adults)
                add("claims", ages, nation, rent, ("claims", *full), **base)
                add(
                    "does not claim",
                    ages,
                    nation,
                    rent,
                    ("none", *full),
                    unit=dict(would_claim_uc_at_legacy_closure=False),
                    **base,
                )
                if earn == 0:
                    hb, uc = full
                    low = other / 52 <= 95.55
                    if low:
                        add(
                            "accommodation entered",
                            ages,
                            nation,
                            rent,
                            ("keeps", rent, 0),
                            unit=dict(in_specified_or_temporary_accommodation=True),
                            **base,
                        )
                        add(
                            "accommodation not entered",
                            ages,
                            nation,
                            rent,
                            ("keeps", rent, 0),
                            **base,
                        )
                    if other == 0:
                        add(
                            "accommodation entered, on UC",
                            ages,
                            nation,
                            rent,
                            ("keeps", rent, uc - rent),
                            unit=dict(
                                in_specified_or_temporary_accommodation=True,
                                would_claim_uc=True,
                            ),
                            **base,
                        )
                        add(
                            "already on UC",
                            ages,
                            nation,
                            rent,
                            ("keeps", 0, uc),
                            unit=dict(would_claim_uc=True),
                            **base,
                        )
            for capital in (6_000.0, 16_000.0, 16_000.01):
                full = hand(1, False, 0, 0, 0, rent, capital)
                add(
                    "savings",
                    (40,),
                    nation,
                    rent,
                    ("claims", *full),
                    savings=capital,
                    adults=1,
                )
            for ages, other in (((68,), 8_000), ((80,), 0), ((75, 72), 8_000)):
                add(
                    "pensioners",
                    ages,
                    nation,
                    rent,
                    ("keeps", rent, 0),
                    other=other,
                    adults=len(ages),
                )
            add(
                "mixed-age couple, saved",
                (82, 50),
                nation,
                rent,
                ("keeps", rent, 0),
                other=6_000,
                adults=2,
            )
            couple = hand(2, False, 0, 0, 0, rent)
            for claim in (True, False):
                add(
                    "mixed-age couple, not saved"
                    + (", claims" if claim else ", does not claim"),
                    (69, 50),
                    nation,
                    rent,
                    ("claims" if claim else "none", *couple),
                    unit=dict(would_claim_uc_at_legacy_closure=claim),
                    adults=2,
                )
            add(
                "saved ESA with an appointee",
                (45,),
                nation,
                rent,
                ("keeps", rent, 0),
                people=dict(
                    esa_income_reported=4_968.6, esa_income_appointee_saving=True
                ),
                adults=1,
            )
            add(
                "no Housing Benefit report",
                (40,),
                nation,
                rent,
                ("keeps", 0, 0),
                hb=0.0,
                adults=1,
            )
    return out


def law_amounts(home, year, protected):
    route, hb, uc = home["law"]
    if route == "keeps":
        return hb, uc
    days = 178 if home["nation"] == "NORTHERN_IRELAND" else 86
    before = days / 365 if year == 2026 else 0
    if route == "none":
        return hb * before, 0
    # A claim runs Housing Benefit on for two weeks (SI 2014/1230 reg 8(2A)).
    run_on = 14 / 365 if year == 2026 else 0
    if protected:  # regs 52 and 55: the claim tops UC up to the old total
        uc = max(uc, hb)
    return hb * (before + run_on), uc * (1 - before)


def situation(all_homes, year):
    people, benunits, households = {}, {}, {}
    for i, home in enumerate(all_homes):
        names = []
        for j, age in enumerate(home["ages"]):
            person = dict(age={year: age})
            if j == 0:
                person["employment_income"] = {year: home.get("earn", 0)}
                person["private_pension_income"] = {year: home.get("other", 0)}
                person["weekly_hours"] = {year: 10 if home.get("earn") else 0}
                person["housing_benefit_reported"] = {
                    year: home.get("hb", home["rent"])
                }
                for name, value in home["people"].items():
                    person[name] = {year: value}
            person["is_claimant_or_partner"] = {year: j < home["adults"]}
            people[f"p{i}_{j}"] = person
            names.append(f"p{i}_{j}")
        unit = dict(would_claim_uc=False)
        unit.update(home["unit"])
        benunits[f"b{i}"] = {
            "members": names,
            **{name: {year: value} for name, value in unit.items()},
        }
        households[f"h{i}"] = dict(
            members=names,
            rent={year: home["rent"]},
            savings={year: home.get("savings", 0.0)},
            tenure_type={year: "RENT_FROM_COUNCIL"},
            region={year: home["nation"]},
        )
    return dict(people=people, benunits=benunits, households=households)


NAMES = ["housing_benefit", "universal_credit"]


def results(all_homes, year, keep):
    reform = {name: {SPAN: value} for name, value in RATES.items()}
    if keep:
        for place in ("great_britain", "northern_ireland"):
            reform[f"{P}.{place}"] = {"2015-01-01.2040-12-31": 1}
    sim = Simulation(situation=situation(all_homes, year), reform=reform)
    values = [np.asarray(sim.calculate(n, year), dtype=float) for n in NAMES]
    rest = np.asarray(
        sim.calculate("household_net_income", year), dtype=float
    )
    return np.column_stack([*values, rest])


def has_parameter():
    dwp = CountryTaxBenefitSystem().parameters.gov.dwp
    return hasattr(dwp.housing_benefit, "working_age_awards_payable")


@pytest.mark.parametrize("year", YEARS)
def test_homes(year):
    all_homes = homes()
    lines = [f"YEAR {year} homes {len(all_homes)}"]
    if not has_parameter():
        base = results(all_homes, year, False)
        digest = hashlib.sha256(np.round(base, 1).tobytes()).hexdigest()[:12]
        lines.append(f"DIGEST {year} {digest} sum {base.sum(axis=0).round(2)}")
        raise AssertionError("\n".join(lines))
    base, now = results(all_homes, year, True), results(all_homes, year, False)
    digest = hashlib.sha256(np.round(base, 1).tobytes()).hexdigest()[:12]
    lines.append(f"DIGEST {year} {digest} sum {base.sum(axis=0).round(2)}")
    moved = np.abs(now - base).max(axis=1) > 0.005
    kinds = list(dict.fromkeys(h["kind"] for h in all_homes))
    if year == 2025:
        lines.append(f"moved {int(moved.sum())}")
        raise AssertionError("\n".join(lines))
    for protected in (False, True):
        lines.append("with transitional protection" if protected else "without")
        law = np.array([law_amounts(h, year, protected) for h in all_homes])
        old = np.abs(base[:, :2].sum(axis=1) - law.sum(axis=1))
        new = np.abs(now[:, :2].sum(axis=1) - law.sum(axis=1))
        step = old - new
        quiet = []
        for kind in [*kinds, "ALL"]:
            of = np.array([kind in ("ALL", h["kind"]) for h in all_homes])
            s = step[of]
            near = np.abs(now[:, :2] - law).max(axis=1) <= 0.03
            if near[of].all() and not moved[of].any():
                quiet.append(f"{kind} {of.sum()}")
                continue
            if protected and "laim" not in kind and kind != "ALL":
                continue
            worst = np.flatnonzero(of)[np.argmin(s)]
            text = (
                f"{kind[:44]}|n{of.sum()} mv{int(moved[of].sum())} "
                f"near{int((s > 0.03).sum())} far{int((s < -0.03).sum())} "
                f"same{int((np.abs(s) <= 0.03).sum())} "
                f"best{s.max():.0f} worst{s.min():.0f} ex{int(near[of].sum())}"
            )
            picks = [("W", worst)] if s.min() < -0.03 else []
            wrong = np.flatnonzero(of & ~near)
            if len(wrong) and year != 2026 and kind != "ALL":
                picks.append(("X", wrong[0]))
            for tag, i in picks:
                h = all_homes[i]
                text += (
                    f" {tag}:{h['nation'][:2]}{h['ages']}e{h.get('earn', 0)}"
                    f"o{h.get('other', 0)}r{h['rent']:.0f}"
                    f" law{law[i].round(1)} was{base[i, :2].round(1)}"
                    f" now{now[i, :2].round(1)}"
                )
            lines.append(text)
        if quiet and not protected:
            lines.append("EXACT, NOTHING MOVED: " + "; ".join(quiet))
    raise AssertionError("\n".join(lines))
