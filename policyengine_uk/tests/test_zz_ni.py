"""Prints Income Support on main for made-up homes."""
import traceback

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
NI, GB = "NORTHERN_IRELAND", "LONDON"
NAMES = [
    "income_support",
    "income_support_applicable_amount",
    "income_support_applicable_income",
    "income_support_earnings_disregard",
    "income_support_disability_premium",
    "housing_benefit",
]


def carer(age=48, **k):
    return dict({"age": age, "care_hours": 40, "income_support_reported": 100}, **k)


def lone(**k):
    return dict({"age": 35, "income_support_reported": 100}, **k)


IIDB = 2303.60
K = {"age": 3}
TWO = [{"age": 2}, {"age": 7}]
CASES = [
    # name, year, region, adults, children, rent
    ("N1 NI carer pay 1040 iidb 1151.80", 2024, NI, [carer(50, employment_income=1040, iidb_reported=1151.80)], [], 0),
    ("N2 NI partner crossing 6 Nov", 2024, NI, [carer(), dict(age=65, date_of_birth=19581106, iidb_reported=IIDB)], [], 0),
    ("N2b NI partner crossing 6 Mar", 2024, NI, [carer(), dict(age=65, date_of_birth=19590306, iidb_reported=IIDB)], [], 0),
    ("N3 NI IB no term", 2024, NI, [lone(incapacity_benefit_reported=2000, iidb_reported=IIDB)], TWO, 0),
    ("N3 NI IB long", 2024, NI, [lone(incapacity_benefit_reported=2000, incapacity_benefit_long_term=1, iidb_reported=IIDB)], TWO, 0),
    ("N3 NI IB short", 2024, NI, [lone(incapacity_benefit_reported=2000, incapacity_benefit_long_term=0, iidb_reported=IIDB)], TWO, 0),
    ("N4 NI credits", 2024, NI, [lone(pip_m=1492.40, receives_limited_capability_for_work_credits=True, iidb_reported=IIDB)], [K], 0),
    ("N5 NI tenant pension", 2024, NI, [lone(iidb_reported=11518, private_pension_income=3120)], TWO, 7800),
    ("N5 NI tenant", 2024, NI, [lone(iidb_reported=11518)], TWO, 5200),
    # The same facts in England show the model's sum once the payment counts.
    ("E1 GB carer pay 1040 iidb 1151.80", 2024, GB, [carer(50, employment_income=1040, iidb_reported=1151.80)], [], 0),
    ("E3 GB IB no term", 2024, GB, [lone(incapacity_benefit_reported=2000, iidb_reported=IIDB)], TWO, 0),
    ("E3 GB IB long", 2024, GB, [lone(incapacity_benefit_reported=2000, incapacity_benefit_long_term=1, iidb_reported=IIDB)], TWO, 0),
    ("E4 GB credits", 2024, GB, [lone(pip_m=1492.40, receives_limited_capability_for_work_credits=True, iidb_reported=IIDB)], [K], 0),
    ("E5 GB tenant pension", 2024, GB, [lone(iidb_reported=11518, private_pension_income=3120)], TWO, 7800),
    ("E5 GB tenant", 2024, GB, [lone(iidb_reported=11518)], TWO, 5200),
    # Great Britain's four kinds, and two plainer ones.
    ("G1 GB partner 66 on 6 Oct afcs 2444", 2024, GB, [carer(), dict(age=66, date_of_birth=19581006, afcs_reported=2444)], [], 0),
    ("G1b GB partner 66 on 6 Oct no payment", 2024, GB, [carer(), dict(age=66, date_of_birth=19581006)], [], 0),
    ("G2 GB two war widows 26 weeks", 2017, GB, [carer(war_widows_pension_reported=3549, war_widows_pension_weeks=26), dict(age=65, war_widows_pension_reported=3549, war_widows_pension_weeks=26)], [], 0),
    ("G3 GB afcs and war widow 26 weeks", 2024, GB, [carer(dla_m=1492.40, afcs_reported=3068), dict(age=70, war_widows_pension_reported=4633.20, war_widows_pension_weeks=26)], [], 0),
    ("G4 GB dla_m partner pay", 2024, GB, [carer(dla_m=1492.40), dict(age=70, employment_income=1040, afcs_reported=7545.20)], [], 0),
    ("G5 GB partner war widow 26 weeks", 2024, GB, [carer(), dict(age=70, war_widows_pension_reported=4633.20, war_widows_pension_weeks=26)], [], 0),
    ("G6 GB lone war widow 1300 26 weeks", 2024, GB, [lone(war_widows_pension_reported=1300, war_widows_pension_weeks=26)], [K], 0),
    ("G6 GB lone war widow 1300 full year", 2024, GB, [lone(war_widows_pension_reported=1300)], [K], 0),
    # Controls.
    ("C1 NI lone none", 2024, NI, [lone()], [K], 0),
    ("C2 NI carer pay no payment", 2024, NI, [carer(50, employment_income=1040)], [], 0),
    ("C3 NI mixed age none", 2024, NI, [carer(), dict(age=70)], [], 0),
    ("C4 NI MA 20 weeks", 2024, NI, [lone(maternity_allowance_reported=1800, maternity_allowance_weeks=20)], [K], 0),
    ("C5 NI afcs only", 2024, NI, [lone(afcs_reported=2444)], [K], 0),
    ("C6 NI child iidb", 2024, NI, [lone()], [dict(K, iidb_reported=500)], 0),
    ("C7 GB lone iidb", 2024, GB, [lone(iidb_reported=IIDB)], [K], 0),
    ("C8 GB mixed age afcs", 2024, GB, [carer(), dict(age=70, afcs_reported=2444)], [], 0),
    ("C9 NI mixed age sda 2025", 2025, NI, [dict(age=60, income_support_reported=100, care_hours=40), dict(age=70, iidb_reported=2000)], [], 0),
    # Homes for the order.
    ("O1 NI couple partner sda", 2024, NI, [carer(51), dict(age=53, sda_reported=1)], [], 0),
    ("O2 NI lone iidb", 2024, NI, [lone(iidb_reported=IIDB)], [K], 0),
    ("O2z NI lone iidb 0 entered", 2024, NI, [lone(iidb_reported=0, sda_reported=0)], [K], 0),
    ("O3 NI both sda 2025", 2025, NI, [carer(51, sda_reported=1), dict(age=53, sda_reported=1)], [], 0),
    ("O4 NI carer iidb 26 weeks", 2024, NI, [carer(50, iidb_reported=1151.80)], [], 0),
    ("O5 NI carer couple carer pay 1040", 2024, NI, [carer(employment_income=1040, iidb_reported=IIDB), dict(age=50)], [], 0),
    ("O6 NI carer couple both pay 1040", 2024, NI, [carer(employment_income=1040, iidb_reported=IIDB), dict(age=50, employment_income=1040)], [], 0),
    ("O7 NI carer pay 1040.01", 2024, NI, [carer(50, employment_income=1040.01, iidb_reported=1151.80)], [], 0),
    ("O7 NI carer pay 1039.99", 2024, NI, [carer(50, employment_income=1039.99, iidb_reported=1151.80)], [], 0),
    ("O8 NI lone sda", 2024, NI, [lone(sda_reported=1)], [K], 0),
    ("O9 NI lone capital 16000", 2024, NI, [lone(iidb_reported=IIDB)], [K], 0, 16000),
    ("O9 NI lone capital 16000.01", 2024, NI, [lone(iidb_reported=IIDB)], [K], 0, 16000.01),
    ("O10 NI iidb and afcs", 2024, NI, [lone(iidb_reported=IIDB, afcs_reported=1040)], [K], 0),
    ("O11 NI iidb and MA 20 weeks", 2024, NI, [lone(iidb_reported=IIDB, maternity_allowance_reported=1800, maternity_allowance_weeks=20)], [K], 0),
    ("O12 NI iidb 2019", 2019, NI, [lone(iidb_reported=1861.60)], [K], 0),
    ("O13 NI iidb 2015", 2015, NI, [lone(iidb_reported=1747.20)], [K], 0),
    ("O14 NI iidb 2026", 2026, NI, [lone(iidb_reported=IIDB)], [K], 0),
    ("O15 NI sda with IB no term", 2024, NI, [lone(sda=1000, incapacity_benefit_reported=500)], [K], 0),
    ("O16 NI loss and iidb", 2024, NI, [lone(iidb_reported=IIDB, self_employment_income=-520)], [K], 0),
    ("O17 NI mixed age sda", 2024, NI, [carer(), dict(age=70, iidb_reported=IIDB)], [], 0),
    *[(f"OL NI lone iidb {a}", 2024, NI, [lone(iidb_reported=a)], [K], 0) for a in (4705.99, 4706, 4706.01)],
    *[(f"EL GB lone iidb {a}", 2024, GB, [lone(iidb_reported=a)], [K], 0) for a in (4705.99, 4706, 4706.01)],
    ("E5b GB carer couple carer pay 1040", 2024, GB, [carer(employment_income=1040, iidb_reported=IIDB), dict(age=50)], [], 0),
    ("E6 GB carer couple both pay 1040", 2024, GB, [carer(employment_income=1040, iidb_reported=IIDB), dict(age=50, employment_income=1040)], [], 0),
    ("E7 GB carer pay 1040.01", 2024, GB, [carer(50, employment_income=1040.01, iidb_reported=1151.80)], [], 0),
    ("E3s GB both sda 2025", 2025, GB, [carer(51, sda_reported=1), dict(age=53, sda_reported=1)], [], 0),
    ("E11 GB iidb and MA 20 weeks", 2024, GB, [lone(iidb_reported=IIDB, maternity_allowance_reported=1800, maternity_allowance_weeks=20)], [K], 0),
    ("E16 GB loss and iidb", 2024, GB, [lone(iidb_reported=IIDB, self_employment_income=-520)], [K], 0),
    ("P1 NI born 5 Apr 1959", 2024, NI, [carer(), dict(age=65, date_of_birth=19590405, iidb_reported=IIDB)], [], 0),
    ("P2 NI born 6 Apr 1959", 2024, NI, [carer(), dict(age=65, date_of_birth=19590406, iidb_reported=IIDB)], [], 0),
    ("P3 NI born 6 Oct 1958", 2024, NI, [carer(), dict(age=66, date_of_birth=19581006, iidb_reported=IIDB)], [], 0),
    ("P4 NI born 7 Oct 1958", 2024, NI, [carer(), dict(age=65, date_of_birth=19581007, iidb_reported=IIDB)], [], 0),
    ("P5 NI partner 65 2019", 2019, NI, [carer(), dict(age=65, iidb_reported=1861.60)], [], 0),
    ("P6 NI two iidb", 2024, NI, [carer(iidb_reported=IIDB), dict(age=50, iidb_reported=IIDB)], [], 0),
    *[(f"P7 NI partner pay {a}", 2024, NI, [carer(iidb_reported=IIDB), dict(age=50, employment_income=a)], [], 0) for a in (520, 520.01, 1040)],
    ("P8 NI carer pay partner sda", 2024, NI, [carer(employment_income=1040), dict(age=53, sda_reported=1)], [], 0),
    *[(f"P9 NI capital {a}", 2024, NI, [lone(iidb_reported=IIDB)], [K], 0, a) for a in (6000, 6000.01)],
    ("P10 NI negative iidb", 2024, NI, [lone(iidb_reported=-100)], [K], 0),
    ("P11 NI tenant 4 children", 2024, NI, [lone(iidb_reported=11518, private_pension_income=4680)], TWO + [{"age": 9}, {"age": 11}], 9100),
    ("P12 NI tenant 4 children 2025", 2025, NI, [lone(iidb_reported=11715.60, private_pension_income=4760)], TWO + [{"age": 9}, {"age": 11}], 9100),
    ("P13 NI sda 2024 WPA", 2024, NI, [lone(sda_reported=1, widowed_parents_allowance=5881.20)], [K], 0),
    ("P14 NI blind carer iidb", 2024, NI, [carer(50, iidb_reported=IIDB, is_blind=True)], [], 0),
    ("G7 GB lone war widow 4633.20 26 weeks", 2024, GB, [lone(war_widows_pension_reported=4633.20, war_widows_pension_weeks=26)], [K], 0),
]


def run(case):
    name, year, region, adults, children, rent, *rest = case
    people = {}
    for i, p in enumerate(adults + children):
        people[f"p{i}"] = {k: {year: v} for k, v in p.items()}
        people[f"p{i}"]["is_claimant_or_partner"] = {year: i < len(adults)}
    unit = {
        "members": list(people),
        "would_claim_IS": {year: True},
        "would_claim_uc": {year: False},
        "would_claim_pc": {year: False},
        "would_claim_housing_benefit": {year: bool(rent)},
    }
    if rest:
        unit["income_support_assessable_capital"] = {year: rest[0]}
    home = {"members": list(people), "region": {year: region}}
    if rent:
        people["p0"]["housing_benefit_reported"] = {year: rent}
        people["p0"]["is_liable_for_household_rent"] = {year: True}
        home.update(
            rent={year: rent},
            tenure_type={year: "RENT_FROM_COUNCIL"},
            council_tax={year: 0},
        )
    sim = Simulation(
        situation={"people": people, "benunits": {"f": unit}, "households": {"h": home}}
    )
    got = [round(float(sim.calculate(n, year).sum()), 4) for n in NAMES]
    got.append(round(float(sim.calculate("carers_allowance", year).sum()), 4))
    return got


def two_families():
    """A second family in the home: only the first has the payment."""
    people = {
        "a": {"age": {2024: 35}, "iidb_reported": {2024: IIDB}},
        "b": {"age": {2024: 3}, "iidb_reported": {2024: 0}},
        "c": {"age": {2024: 35}, "iidb_reported": {2024: 0}},
        "d": {"age": {2024: 3}, "iidb_reported": {2024: 0}},
    }
    for name, person in people.items():
        person["is_claimant_or_partner"] = {2024: name in "ac"}
        person["income_support_reported"] = {2024: 100 * (name in "ac")}
    units = {
        key: {
            "members": list(key),
            "would_claim_IS": {2024: True},
            "would_claim_uc": {2024: False},
            "would_claim_pc": {2024: False},
        }
        for key in ("ab", "cd")
    }
    home = {"members": list("abcd"), "region": {2024: NI}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": {"h": home}}
    )
    return sim.calculate("income_support", 2024).tolist()


def test_ni():
    out = ["name|year|IS|amount|income|earn_disregard|disab_premium|HB|CA"]
    for case in CASES:
        try:
            out.append("|".join([case[0], str(case[1]), *map(str, run(case))]))
        except Exception as e:
            where = traceback.extract_tb(e.__traceback__)[-1]
            out.append(f"{case[0]}|{case[1]}|STOP {type(e).__name__} {str(e)[:150]} {where.filename.split('/')[-1]}:{where.lineno}")
    out.append(f"TWO {two_families()}")
    raise AssertionError("\n" + "\n".join("DIAG " + o for o in out))
