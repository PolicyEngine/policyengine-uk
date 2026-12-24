"""Throwaway table for one review: made-up households. Not for merging."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

N = 160
NATIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OUT = [
    "household_net_income", "universal_credit", "income_tax",
    "national_insurance", "child_benefit", "tax_free_childcare", "travel_grant",
    "lifetime_isa_withdrawal_charge", "best_start_foods",
    "best_start_pregnancy_and_baby_payment", "maternity_allowance", "ssmg",
    "stamp_duty_land_tax", "lbtt", "land_transaction_tax",
]
YEAR_INPUTS = {
    "best_start_expected_babies": [0, 1, 2, 3],
    "best_start_foods_pregnancy_paid_weeks": [0, 0, 28, 52],
    "best_start_pregnancy_weeks": [0, 0, 24, 25, 40],
    "is_before_child_benefit_terminal_date": [False, True],
    "is_in_child_benefit_extension_period": [False, True],
    "lifetime_isa_withdrawals": [0, 0, -100, 1000, 20000],
    "lifetime_isa_withdrawals_towards_first_home": [0, 1000],
    "tax_free_childcare_on_adoption_leave": [False, False, True],
    "tax_free_childcare_on_carers_leave": [False, False, True],
    "tax_free_childcare_on_qualifying_leave": [False, False, True],
    "tax_free_childcare_on_shared_parental_leave": [False, False, True],
    "tax_free_childcare_qualifying_temporary_absence": [False, False, True],
    "tax_free_childcare_self_employment_start_up_period": [False, False, True],
    "travel_grant_eligible_expenses": [0, -50, 303, 304, 2000],
    "uc_is_adopter_in_first_year": [False, False, True],
    "uc_is_in_pregnancy_or_post_confinement_period": [False, False, True],
    "uc_is_in_startup_period": [False, False, True],
    "uc_is_responsible_foster_parent_of_child_under_one": [False, False, True],
}
TRAVEL = {"travel_grant_eligible_expenses": [0, -50, 303, 304, 2000, 9000]}
BIRTH = {
    "statutory_maternity_pay": [0, 0, -500, 187.18, 7000, 12000],
    "statutory_paternity_pay": [0, 0, 374.36],
    "maternity_allowance_reported": [0, 0, 0, 7000],
    "ssmg_reported": [0, 0, 500],
}
HOMES = {
    "property_purchased": [False, True],
    "additional_residential_property_purchased": [0, 0, -1, 39999, 40000, 125000, 250000, 1500000],
    "non_residential_property_purchased": [0, 0, 150000, 400000],
}
SHORT = {
    "household_net_income": "net", "universal_credit": "uc", "income_tax": "it", "national_insurance": "ni",
    "child_benefit": "cb", "tax_free_childcare": "tfc", "travel_grant": "tg", "lifetime_isa_withdrawal_charge": "lisa",
    "best_start_foods": "bsf", "best_start_pregnancy_and_baby_payment": "bsg", "maternity_allowance": "ma",
    "stamp_duty_land_tax": "sdlt", "land_transaction_tax": "ltt",
}
GROUPS = {"year": YEAR_INPUTS, "travel": TRAVEL, "birth": BIRTH, "homes": HOMES}


def draw(seed, start):
    rng = np.random.default_rng(seed)
    pick = lambda options: options[rng.integers(len(options))]
    people, benunits, households = {}, {}, {}

    def adult(name, age):
        people[name] = {
            "age": {start: int(age)},
            "employment_income": {start: float(pick([0, 0, 4000, 9000, 12570, 30000, 50270, 60000, 95000, 99999, 100000, 125140]))},
            "self_employment_income": {start: float(pick([0, 0, 0, 4000, -2000, 30000]))},
            "hours_worked": {start: float(pick([0, 832, 1900]))},
            "travel_grant_abroad_placement": {start: bool(pick([0, 1]))},
            "would_claim_travel_grant": {start: True},
            "travel_grant_household_income": {y: 0.0 for y in range(start, start + 5)},
            "travel_grant_income_assessed_support": {y: True for y in range(start, start + 5)},
        }
        if people[name]["self_employment_income"][start] > 0 and rng.random() < 0.7:
            people[name]["employment_status"] = {start: "FT_SELF_EMPLOYED"}

    for h in range(N):
        members = []
        for b in range(1 + (rng.random() < 0.25)):
            unit = []
            for a in range(1 + (rng.random() < 0.55)):
                name = f"h{h}b{b}a{a}"
                adult(name, rng.integers(18, 70))
                unit.append(name)
            for c in range(int(pick([0, 0, 1, 2, 3]))):
                name = f"h{h}b{b}c{c}"
                age = int(pick([0, 1, 2, 4, 9, 15, 16, 17, 18, 19]))
                people[name] = {"age": {start: age}}
                if age >= 16:
                    people[name]["current_education"] = {start: pick(["NOT_IN_EDUCATION", "UPPER_SECONDARY"])}
                elif age < 11:
                    people[name]["childcare_expenses"] = {start: float(pick([0, 5000, 12000]))}
                unit.append(name)
            benunits[f"h{h}b{b}"] = {
                "members": unit,
                "would_claim_uc": {start: bool(rng.random() < 0.7)},
                "would_claim_child_benefit": {start: True},
                "would_claim_tfc": {start: bool(rng.random() < 0.7)},
            }
            members += unit
        households[f"h{h}"] = {
            "members": members,
            "region": {start: NATIONS[h % 5]},
            "rent": {start: float(pick([0, 6000, 15000]))},
            "tenure_type": {start: pick(["RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"])},
            "main_residence_value": {start: float(pick([0, 125000, 300000, 925000]))},
            "council_tax": {start: 1500.0},
        }
    return {"people": people, "benunits": benunits, "households": households}


def enter(simulation, group, seed, t, explicit):
    rng = np.random.default_rng(seed + 1)
    for name, options in GROUPS[group].items():
        variable = simulation.tax_benefit_system.variables[name]
        size = simulation.populations[variable.entity.key].count
        values = np.array(options)[rng.integers(len(options), size=size)]
        simulation.set_input(name, t, values)
        if explicit:
            for later in (t + 1, t + 2):
                simulation.set_input(name, later, np.full(size, variable.default_value))


def table(simulation, names, year):
    rows = {}
    for name in names:
        if name in simulation.tax_benefit_system.variables:
            rows[name] = np.asarray(simulation.calculate(name, year, map_to="household"), dtype=float)
    return rows


def sha(rows):
    text = "|".join(k + ",".join(f"{v:.2f}" for v in np.round(r, 1) + 0.0) for k, r in rows.items())
    return hashlib.sha1(text.encode()).hexdigest()[:8]


@pytest.mark.parametrize("group", list(GROUPS))
@pytest.mark.parametrize("t", [2015, 2018, 2021, 2024, 2025, 2026])
def test_drawn(group, t):
    seed = t * 10 + list(GROUPS).index(group)
    reform = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000} if t == 2024 else None
    sims = []
    for explicit in (False, True):
        s = Simulation(situation=draw(seed, t - 1), reform=reform)
        enter(s, group, seed, t, explicit)
        sims.append(s)
    pairs = [("", *sims)]
    if reform:
        pairs.append(("B", sims[0].baseline, sims[1].baseline))
    lines = []
    for label, carried, zero in pairs:
        head, detail = f"Q{label} {group} {t}", ""
        for year in (t + 2, t - 1, t, t + 1):
            a, b = table(carried, OUT, year), table(zero, OUT, year)
            head += f" {year - t:+d}:{sha(b)}/{sha(a)}"
            if year == t + 1:
                differ = {SHORT.get(k, k): int((abs(a[k] - b[k]) > 0.01).sum()) for k in a}
                differ = " ".join(f"{k}{v}" for k, v in differ.items() if v)
                change = b["household_net_income"] - a["household_net_income"]
                nations = [int((abs(change[i::5]) > 0.01).sum()) for i in range(5)]
                detail = (
                    f"R{label} {group} {t} {differ} lose{int((change < -0.01).sum())}/{change.min():.0f} "
                    f"gain{int((change > 0.01).sum())}/{change.max():.0f} nations{nations}"
                )
                worst = int(np.argmax(change))
                if change[worst] > 0.01:
                    detail += " topgain:" + ",".join(f"{SHORT.get(k, k)}{b[k][worst] - a[k][worst]:.0f}" for k in a if abs(b[k][worst] - a[k][worst]) > 0.5)
        lines += [head, detail]
    pytest.fail("\n".join(["", *lines]))


def one(person=None, partner=None, child=None, region="LONDON", benunit=None, home=None, default=2025):
    people = {"mother": {"age": {default: 35}, **(person or {})}}
    if partner is not None:
        people["partner"] = {"age": {default: 35}, **partner}
    if child is not None:
        people["child"] = child
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"b": {"members": members, **(benunit or {})}},
            "households": {"h": {"members": members, "region": {default: region}, "rent": {default: 0}, "council_tax": {default: 0}, **(home or {})}},
        }
    )


def net(s, y, name="household_net_income"):
    return round(float(s.calculate(name, y).sum()), 2)


def test_facts():
    out = []
    w = {"employment_income": {2026: 30_000}}
    baby = {"age": {2026: 0}}
    d = dict(default=2026)
    for label, e in (
        ("none", {}), ("smp7000", {"statutory_maternity_pay": {2026: 7000}}),
        ("spp390", {"statutory_paternity_pay": {2026: 390}}), ("ssmg500", {"ssmg_reported": {2026: 500}}),
    ):
        s = one({**w, **e}, child=baby, **d)
        out.append(f"{label} net27={net(s, 2027)} smp27={net(s, 2027, 'statutory_maternity_pay')}")
    for claim in (True, False):
        for kid in (baby, None):
            for amount in (0, 7000):
                s = one({"maternity_allowance_reported": {2026: amount}}, child=kid, benunit={"would_claim_uc": {2026: claim}}, **d)
                out.append(f"MA{amount} uc={claim} baby={kid is not None} net27={net(s, 2027)} uc27={net(s, 2027, 'universal_credit')} ma27={net(s, 2027, 'maternity_allowance')}")
    for amount in (0, 7000):
        s = one({"employment_income": {2026: 95_000}, "statutory_maternity_pay": {2026: amount}}, {"employment_income": {2026: 30_000}},
                {"age": {2026: 3}, "childcare_expenses": {2026: 15_000}}, **d)
        out.append(f"couple95k smp{amount} net26={net(s, 2026)} net27={net(s, 2027)}")
    pytest.fail("\n" + "\n".join("F " + " ; ".join(out[i : i + 3]) for i in range(0, len(out), 3)))


def test_facts_two():
    out = []
    home = {"property_purchased": {2026: True}, "main_residence_value": {2026: 300_000}}
    buyer = {"lifetime_isa_withdrawals": {2026: 10_000}, "lifetime_isa_withdrawals_towards_first_home": {2026: 10_000},
             "lifetime_isa_first_time_buyer": {2026: True}, "lifetime_isa_months_since_first_payment": {2026: 24}}
    home.update({"main_residential_property_purchased_is_in_uk": {2026: True}, "main_residential_property_purchased_with_mortgage": {2026: True},
                 "main_residential_property_purchased_is_first_home": {2026: True}})
    s = one(buyer, home=home, default=2026)
    out.append(f"LISA 10,000 for a first home in 2026: charge {[net(s, y, 'lifetime_isa_withdrawal_charge') for y in (2026, 2027, 2028)]}")
    s = one({"statutory_maternity_pay": 7000, "employment_income": 30_000, "travel_grant_eligible_expenses": 2000})
    out.append(f"undated smp {[net(s, y, 'statutory_maternity_pay') for y in (2025, 2026, 2027)]} wage {[net(s, y, 'employment_income') for y in (2025, 2026)]} travel {[net(s, y, 'travel_grant_eligible_expenses') for y in (2025, 2026)]}")
    for months in (["2026-06"], ["2026-10", "2026-11", "2026-12", "2027-01", "2027-02"], ["2027-02"]):
        s = one({"statutory_maternity_pay": {m: 700 for m in months}})
        out.append(f"smp by month {months}: {[net(s, y, 'statutory_maternity_pay') for y in (2025, 2026, 2027, 2028)]}")
    s = one({"statutory_maternity_pay": {2026: 6000}})
    out.append(f"smp asked for by month 2026-05,2027-05: {[net(s, m, 'statutory_maternity_pay') for m in ('2026-05', '2027-05')]}")
    s = one(home={"main_residential_property_purchased": {2026: 300_000}})
    out.append(f"price only: sdlt {[net(s, y, 'stamp_duty_land_tax') for y in (2026, 2027)]}")
    pytest.fail("\n" + "\n".join("F " + " ; ".join(out[i : i + 3]) for i in range(0, len(out), 3)))


def test_dataset():
    rng = np.random.default_rng(5)
    n = 60
    ids = np.arange(1, n + 1)
    person = {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": rng.integers(18, 60, n),
              "employment_income": rng.choice([0.0, 9000.0, 30000.0, 60000.0], n)}
    for name, options in {**BIRTH, **YEAR_INPUTS}.items():
        if name != "best_start_expected_babies":
            person[name] = rng.choice(np.array(options), n)
    household = {"household_id": ids, "household_weight": np.ones(n), "region": [NATIONS[i % 5] for i in range(n)],
                 "tenure_type": ["OWNED_OUTRIGHT"] * n, "rent": np.zeros(n), "council_tax": np.zeros(n), "main_residence_value": np.full(n, 3e5)}
    for name, options in HOMES.items():
        household[name] = rng.choice(np.array(options), n)
    s = Simulation(dataset=UKSingleYearDataset(person=pd.DataFrame(person), benunit=pd.DataFrame({"benunit_id": ids}),
                                               household=pd.DataFrame(household), fiscal_year=2025))
    out = []
    for y in (2025, 2026, 2030, 2034):
        out.append(f"{y} birth+homes={sha(table(s, [*BIRTH, *HOMES], y))} year={sha(table(s, YEAR_INPUTS, y))} sums={[round(float(s.calculate(k, y).sum())) for k in BIRTH]}")
    pytest.fail("\n" + "\n".join("F " + " ; ".join(out[i : i + 3]) for i in range(0, len(out), 3)))
