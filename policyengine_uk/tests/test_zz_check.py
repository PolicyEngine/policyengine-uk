"""Throwaway check: not for the pull request."""

import numpy as np
import pytest

from policyengine_uk import Simulation

READERS = [
    "has_own_esa_award",
    "is_on_income_related_esa",
    "is_housing_benefit_benefit_cap_exempt_specified_benefit",
    "is_uc_benefit_cap_exempt_specified_benefit",
]


def show(lines):
    out = " || ".join(str(line) for line in lines)
    raise AssertionError("\n".join(out[i : i + 340] for i in range(0, len(out), 340)))


def old_rule(person, period, couple=None):
    if couple is None:
        couple = person("is_claimant_or_partner", period)
    first = person("is_benunit_head", period) * 1_000 + person("age", period)
    return couple & (person.get_rank(person.benunit, -first, condition=couple) == 0)


def spaces(simulation):
    found = []
    for name in READERS + ["cold_weather_payment"]:
        variable = simulation.tax_benefit_system.get_variable(name)
        for formula in variable.formulas.values():
            space = formula.__globals__
            if "holds_couple_esa_award" in space:
                space = space["holds_couple_esa_award"].__globals__
            found.append(space)
    return found


def draw(year, seed, number, component):
    rng = np.random.default_rng(seed)
    pick = lambda options: options[rng.integers(len(options))]
    people, benunits, households, facts = {}, {}, {}, []
    for n in range(number):
        ages = [pick([16, 17, 18, 24, 45, 60, 65, 66, 67, 70]) for _ in (0, 1)]
        hours = [pick([0, 0, 0, 10, 15, 16, 23, 24, 30]) for _ in (0, 1)]
        reports = pick(["none"] * 6 + ["one", "both", "entered+one", "nil"])
        reporter = pick([0, 1])
        fact = dict(
            ages=ages,
            hours=hours,
            carer=pick([None, None, 0, 1]),
            head=pick([None, 0, 1]),
            uc=pick([False, True, None]),
            disabled=pick([None, 0, 1]),
            student=pick([None, None, None, 0, 1]),
            contrib=pick([None, None, None, 0, 1]),
            reports=reports,
            reporter=reporter,
            kids=pick([[], [], [3], [8, 10, 12]]),
            third=pick([None] * 6 + ["plain", "reports"]),
            region=pick(["NORTH_EAST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]),
            rent=pick([0, 6_000, 24_000]),
        )
        members = []
        for i in (0, 1):
            one = {
                "age": {year: ages[i]},
                "is_claimant_or_partner": {year: True},
                "weekly_hours": {year: hours[i]},
                "employment_income": {year: 640 * hours[i]},
                "is_carer_for_benefits": {year: fact["carer"] == i},
                "esa_contrib": {year: 3_000 if fact["contrib"] == i else 0},
                "current_education": {
                    year: "TERTIARY" if fact["student"] == i else "NOT_IN_EDUCATION"
                },
                "is_disabled_for_benefits": {year: fact["disabled"] == i},
                "esa_income_reported": {
                    year: 2_500
                    if reports == "both"
                    or (reports in ("one", "entered+one") and reporter == i)
                    else 0
                },
                "is_benunit_head": {
                    year: (i == fact["head"])
                    if fact["head"] is not None
                    else i == int(ages[1] > ages[0])
                },
            }
            if component:
                one["esa_includes_support_component"] = {year: bool(rng.integers(2))}
            people[f"p{n}_{i}"] = one
            members.append(f"p{n}_{i}")
        for k, age in enumerate(fact["kids"]):
            people[f"p{n}_k{k}"] = {
                "age": {year: age},
                "is_claimant_or_partner": {year: False},
                "is_benunit_head": {year: False},
            }
            members.append(f"p{n}_k{k}")
        if fact["third"]:
            people[f"p{n}_t"] = {
                "age": {year: 25},
                "is_claimant_or_partner": {year: False},
                "is_benunit_head": {year: False},
                "esa_income_reported": {
                    year: 2_000 if fact["third"] == "reports" else 0
                },
            }
            members.append(f"p{n}_t")
        unit = {"members": members}
        if reports in ("none", "entered+one"):
            unit["esa_income"] = {year: 4_000}
        benunits[f"b{n}"] = unit
        if fact["uc"] is not None:
            unit["would_claim_uc"] = {year: fact["uc"]}
        households[f"h{n}"] = {
            "members": members,
            "region": {year: fact["region"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: fact["rent"]},
            "council_tax": {year: 1_500},
        }
        fact["size"] = len(members)
        facts.append(fact)
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    ), facts


def every(simulation, year):
    values, errors = {}, {}
    for name in simulation.tax_benefit_system.variables:
        try:
            values[name] = np.asarray(simulation.calculate(name, year))
        except Exception as error:
            errors[name] = f"{type(error).__name__}: {str(error)[:60]}"
    return values, errors


POPULATION_WIDE = ("decile", "relative_poverty", "fye2011", "percentile")


@pytest.mark.parametrize("component", [False, True])
@pytest.mark.parametrize("year", [2021, 2025, 2026])
def test_claims(year, component, monkeypatch):
    number = 900
    sim, facts = draw(year, year + component, number, component)
    new, new_errors = every(sim, year)
    sim, _ = draw(year, year + component, number, component)
    for space in spaces(sim):
        monkeypatch.setitem(space, "holds_entered_esa_award", old_rule)
    old, old_errors = every(sim, year)
    owner = np.repeat(np.arange(number), [f["size"] for f in facts])
    first = np.flatnonzero(np.r_[True, owner[1:] != owner[:-1]])
    moved = {}
    for name in new:
        if name not in old or any(word in name for word in POPULATION_WIDE):
            continue
        a, b = new[name], old[name]
        differs = np.flatnonzero(a != b) if a.dtype.kind not in "f" else np.flatnonzero(
            ~np.isclose(a, b, atol=0.005, equal_nan=True)
        )
        if len(differs):
            moved[name] = set(owner[differs] if len(a) == len(owner) else differs)
    any_moved = set().union(*moved.values()) if moved else set()
    sp, works = new["is_SP_age"], new["esa_income_claimant_remunerative_work"]
    closed = new["esa_income_report_closed"]
    hours, carer = new["weekly_hours"], new["is_carer_for_benefits"]

    def able(n):
        i = first[n]
        return [
            not sp[i + k]
            and not works[i + k]
            and not (hours[i + 1 - k] >= 24 and not carer[i + 1 - k])
            for k in (0, 1)
        ]

    def brief(n):
        f = {k: v for k, v in facts[n].items() if v not in (None, [], "none")}
        return f, able(n)

    lines = [f"{year} {component}: errors {len(new_errors)} {len(old_errors)} {list(new_errors.items())[:2]}"]
    lines.append(f"couples moved {len(any_moved)} of {number}")
    lines.append("A reported/nil but moved: " + str([brief(n) for n in sorted(any_moved) if facts[n]["reports"] != "none"][:2]))
    lines.append("B both able, same closure, but moved: " + str([brief(n) for n in sorted(any_moved) if all(able(n)) and closed[first[n]] == closed[first[n] + 1]][:2]))
    lines.append(f"different closure: {sum(closed[i] != closed[i + 1] for i in first)}")
    ineligible = new["uc_is_ineligible_partner"]
    for cap in READERS[2:]:
        lost = np.flatnonzero(old[cap].astype(bool) & ~new[cap].astype(bool))
        gained = np.flatnonzero(~old[cap].astype(bool) & new[cap].astype(bool))
        odd = [n for n in lost if not (ineligible[first[n]] or ineligible[first[n] + 1])]
        lines.append(f"C {cap[3:12]} lost {len(lost)} gained {len(gained)} lost with no ineligible partner {len(odd)} {[brief(n) for n in odd[:2]]}")
    holder = new["has_own_esa_award"]
    on = new["is_on_income_related_esa"]
    differ = []
    for n in range(number):
        i = first[n]
        f = facts[n]
        if f["reports"] == "none" and f["contrib"] is None and f["third"] != "reports":
            if list(holder[i : i + 2]) != list(on[i : i + 2]) and new["claimant_or_partner_esa_income"][n] > 0:
                differ.append(n)
    lines.append(f"D holder differs from payee {len(differ)} {[brief(n) for n in differ[:2]]}")
    names = sorted(moved, key=lambda k: -len(moved[k]))
    lines.append(f"E moved {len(names)}: " + " ".join(f"{k}:{len(moved[k])}" for k in names)[:5000])
    show(lines)


STARTS = READERS + [
    "cold_weather_payment",
    "esa_includes_support_component",
    "uc_limited_capability_for_WRA",
    "uc_limited_capability_for_work",
    "universal_credit",
    "claims_universal_credit",
    "esa_income_report_closed",
    "claimant_or_partner_esa_income",
    "esa_income_eligible",
    "is_carer_for_benefits",
    "carers_allowance",
    "esa_income_claimant_remunerative_work",
    "pension_credit",
    "housing_benefit",
    "council_tax_benefit",
    "child_tax_credit",
    "working_tax_credit",
    "income_support",
    "jsa_income",
    "severe_disability_premium",
    "maintenance_loan",
    "winter_heating_payment",
    "is_uc_single_or_joint_claimant",
    "person_legacy_benefits_closed",
    "household_net_income",
    "gov_spending",
]


@pytest.mark.parametrize("year", [2021, 2025, 2026])
@pytest.mark.parametrize("component", [False, True])
def test_start_order(year, component):
    whole, _ = draw(year, 77, 60, component)
    base, bad = {}, []
    for name in reversed(STARTS):
        base[name] = whole.calculate(name, year)
    for name in STARTS:
        sim, _ = draw(year, 77, 60, component)
        try:
            value = np.asarray(sim.calculate(name, year))
        except Exception as error:
            bad.append((name, type(error).__name__, str(error)[:200]))
            continue
        other = np.asarray(base[name])
        if value.dtype.kind == "f":
            same = np.allclose(value, other, atol=0.01)
        else:
            same = (value == other).all()
        if not same:
            bad.append((name, "differs by start"))
    assert not bad, bad


def couple(year, first, second, unit, region="NORTH_EAST", reform=None, extra=None, home=None):
    given = lambda d: {k: {year: v} for k, v in d.items()}
    people = {
        "a": given({"age": 45, "is_claimant_or_partner": True, "is_benunit_head": True, **first}),
        "b": given({"age": 42, "is_claimant_or_partner": True, "is_benunit_head": False, **second}),
    }
    for k, v in (extra or {}).items():
        people[k] = given(v)
    names = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"u": {"members": names, **given(unit)}},
            "households": {"h": {"members": names, **given({"region": region, **(home or {})})}},
        },
        reform=reform,
    )


def test_households():
    lines = []

    def put(label, sim, year, names):
        lines.append(label + ": " + ", ".join(f"{n}={np.round(np.asarray(sim.calculate(n, year)).astype(float), 2).tolist()}" for n in names))

    work = {"weekly_hours": 20, "employment_income": 10_400}
    yes, no = {"esa_includes_support_component": True}, {"esa_includes_support_component": False}
    entered = {"esa_income": 4_000, "would_claim_uc": False}
    seen = ["cold_weather_payment", "claimant_or_partner_esa_income", "has_own_esa_award", "is_on_income_related_esa"]
    for region in ["NORTH_EAST", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]:
        for year in [2021, 2022, 2025, 2026]:
            put(f"P2 head only {region} {year}", couple(year, {**work, **yes}, no, entered, region, home={"cold_weather_payment_periods": 1}), year, seen[:2])
            put(f"P2 partner only {region} {year}", couple(year, {**work, **no}, yes, entered, region, home={"cold_weather_payment_periods": 1}), year, seen[:2])
    put("P2 head only", couple(2025, {**work, **yes}, no, entered), 2025, seen)
    put("P2 partner only", couple(2025, {**work, **no}, yes, entered), 2025, seen)
    for carer in [True, False]:
        put(f"P3 carer {carer}", couple(2025, {"esa_income_reported": 4_000, **yes}, {"esa_income_reported": 1_200, "weekly_hours": 25, "employment_income": 15_600, "is_carer_for_benefits": carer, **no}, {"would_claim_uc": False}), 2025, ["esa_income", "cold_weather_payment"])
    put("contrib partner, both can claim, partner in group", couple(2025, no, {"esa_contrib": 3_000, **yes}, entered), 2025, seen)
    put("contrib partner, default", couple(2025, {}, {"esa_contrib": 3_000}, entered), 2025, seen)
    for amount in [0, -100, 0.004, 0.01, 1]:
        put(f"entered {amount}", couple(2025, {}, {}, {"esa_income": amount, "would_claim_uc": False}), 2025, seen)
    for hours, pay in [(15, 195 * 52), (15, 195.5 * 52), (15, 196 * 52), (16, 195 * 52), (30, 20 * 52), (30, 21 * 52)]:
        put(f"head {hours}h £{pay / 52}", couple(2025, {"weekly_hours": hours, "employment_income": pay}, {}, entered), 2025, seen[:1] + seen[2:3])
    put("reform £30", couple(2025, {**work, **no}, yes, entered, reform={"gov.dwp.cold_weather_payment.amount": {"2025-01-01.2026-12-31": 30}}), 2025, seen[:1])
    put("reform periods 2", couple(2026, {**work, **no}, yes, {"pension_credit": 100, "would_claim_uc": False}, reform={"gov.dwp.cold_weather_payment.periods.NORTH_EAST": {"2026-01-01.2026-12-31": 2}}), 2026, seen[:1])
    for part in [True, False]:
        put(f"UC move head disabled outside, partner group {part}", couple(2025, {**work, "is_disabled_for_benefits": True, **no}, {"is_disabled_for_benefits": False, "esa_includes_support_component": part}, {"esa_income": 4_000, "would_claim_uc": True}), 2025, ["uc_limited_capability_for_WRA", "uc_LCWRA_element", "universal_credit"])
        put(f"UC move partner disabled outside, head group {part}", couple(2025, {**work, "esa_includes_support_component": part}, {"is_disabled_for_benefits": True, **no}, {"esa_income": 4_000, "would_claim_uc": True}), 2025, ["uc_limited_capability_for_WRA", "uc_LCWRA_element", "universal_credit"])
    both = {"esa_income_reported": 4_000}
    put("both report, head works, head group: caps", couple(2025, {**work, **both, **yes}, {"esa_income_reported": 1_200, **no}, {"would_claim_uc": False}), 2025, seen + READERS[2:])
    child = {"c": {"age": 25, "is_claimant_or_partner": False, "is_benunit_head": False, "esa_income_reported": 4_000}}
    put("entered 8000 with child reporting", couple(2025, {}, {}, {"esa_income": 8_000, "would_claim_uc": False}, extra=child), 2025, seen)
    show(lines)
