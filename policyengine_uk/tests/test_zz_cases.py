"""Named cases, printed. Not for the pull request."""
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system
W = "sda_overlapping_benefit_weeks"
C = [
 ("A sp9000", 2026, "LONDON", dict(age=75, state_pension_reported=9000)),
 ("B sp20w", 2026, "LONDON", dict(age=75, state_pension_reported=4826)),
 ("B weeks", 2026, "LONDON", {"age": 75, "state_pension_reported": 4826, W: 20}),
 ("C sp391x20", 2026, "LONDON", dict(age=75, state_pension_reported=7826)),
 ("C weeks", 2026, "LONDON", {"age": 75, "state_pension_reported": 7826, W: 20}),
 ("D wwp314x15", 2026, "LONDON", dict(age=50, war_widows_pension=4710.30)),
 ("D weeks", 2026, "LONDON", {"age": 50, "war_widows_pension": 4710.30, "war_widows_pension_weeks": 15}),
 ("E ib247x24", 2026, "LONDON", dict(age=50, incapacity_benefit=5934)),
 ("E weeks", 2026, "LONDON", {"age": 50, "incapacity_benefit": 5934, W: 24}),
 ("F ma39", 2026, "LONDON", dict(age=50, maternity_allowance=5850)),
 ("F weeks", 2026, "LONDON", {"age": 50, "maternity_allowance": 5850, W: 39}),
 ("G ma+jsa52", 2026, "LONDON", {"age": 50, "maternity_allowance": 5850, "jsa_contrib": 1242.15, W: 52}),
 ("H wpa5200", 2026, "LONDON", dict(age=50, widowed_parents_allowance=5200)),
 ("I wwp80x52", 2026, "LONDON", dict(age=50, war_widows_pension=4160)),
 ("J scot carer wwp9000", 2026, "SCOTLAND", dict(age=60, care_hours=40, war_widows_pension=9000)),
 ("J scot carer wwp9000 52", 2026, "SCOTLAND", dict(age=60, care_hours=40, war_widows_pension=9000, war_widows_pension_weeks=52)),
 ("K scot carer ib24 weeks", 2026, "SCOTLAND", {"age": 60, "care_hours": 40, "incapacity_benefit": 5934, W: 24}),
 ("L ni wwp9000", 2026, "NORTHERN_IRELAND", dict(age=60, war_widows_pension=9000)),
 ("1", 2017, "LONDON", {"age": 40, "maternity_allowance": 479.22, "war_widows_pension": 4746.24, W: 18, "war_widows_pension_weeks": 16}),
 ("2", 2017, "LONDON", {"age": 30, "incapacity_benefit": 3499.11, W: 17}),
 ("3", 2025, "WALES", {"age": 35, "war_widows_pension": 4221.12, W: 16}),
 ("4", 2015, "WALES", {"age": 48, "widowed_parents_allowance": 391.76, "maternity_allowance": 2156.44, W: 13}),
 ("5", 2019, "LONDON", {"age": 45, "maternity_allowance": 1150.38, W: 6}),
]


def test_cases():
    out = []
    for name, year, region, person in C:
        person = {k: {year: v} for k, v in person.items() if k in system.variables}
        s = Simulation(situation={"people": {"p": {"sda_reported": {year: 1}, **person}},
                                  "households": {"h": {"members": ["p"], "region": {year: region}}}})
        row = [float(s.calculate(v, year, map_to="household")[0]) for v in ("sda", "pension_credit", "carers_allowance", "carer_support_payment", "winter_fuel_payment")]
        out.append(f"CASE {name}: " + " ".join(f"{x:.2f}" for x in row))
    rate = {"gov.dwp.sda.maximum": {"2026": 20}}
    for weeks in ({}, {W: {2026: 10}} if W in system.variables else {}):
        s = Simulation(situation={"people": {"p": {"age": {2026: 50}, "sda_reported": {2026: 1}, "esa_contrib": {2026: 955.5}, **weeks}}}, reform=rate)
        out.append(f"CASE rate20 {weeks}: {s.calculate('sda', 2026)[0]:.2f}")
    s = Simulation(situation={"people": {"p": {"age": {2026: 50}, "care_hours": {2026: 40}, "sda_reported": {2026: 1}, "esa_contrib": {2026: 520}}}, "households": {"h": {"members": ["p"], "region": {2026: "SCOTLAND"}}}}, reform=rate)
    out.append(f"CASE rate20 scot carer: {s.calculate('sda', 2026)[0]:.2f} {s.calculate('carer_support_payment', 2026)[0]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)
