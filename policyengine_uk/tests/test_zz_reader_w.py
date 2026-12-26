"""Throwaway table for a reading of #3291. Not for merging."""
import pytest
from policyengine_uk import Simulation

W = "lifetime_isa_withdrawals"
C = "lifetime_isa_withdrawal_charge"
CONF = "uc_is_in_pregnancy_or_post_confinement_period"


def two(a, b, **top):
    return {"people": {"a": {"age": {2026: 30}, W: a}, "b": {"age": {2026: 30}, W: b}},
            "benunits": {k: {"members": [k]} for k in "ab"},
            "households": {k: {"members": [k], "region": {2026: "SCOTLAND"}} for k in "ab"}, **top}


def ni(y, region="NORTHERN_IRELAND", **k):
    return {"people": {"a": {"age": {2019: 30}, "self_employment_income": {2019: 4000, 2020: 4000, 2021: 4000}, "hours_worked": {2019: 1900},
                             "employment_status": {2019: "FT_SELF_EMPLOYED"}, **k}},
            "benunits": {"b": {"members": ["a"], "would_claim_uc": {2019: True}}},
            "households": {"h": {"members": ["a"], "region": {2019: region}, "rent": {2019: 6000}, "council_tax": {2019: 0}}}}


def lodger(profit, region):
    y = 2020
    return {"people": {"p": {"age": {y: 80}, "state_pension_reported": {y: 5000}}, "n": {"age": {y: 30}, "self_employment_income": {y: profit}, "hours_worked": {y: 1900}}},
            "benunits": {"b": {"members": ["p"]}, "c": {"members": ["n"]}},
            "households": {"h": {"members": ["p", "n"], "region": {y: region}, "rent": {y: 6000}, "council_tax": {y: 1500}, "tenure_type": {y: "RENT_FROM_COUNCIL"}}}}


def test_extra():
    L = []

    def show(tag, sim, names, years):
        for y in years:
            row = []
            for n in names:
                try:
                    row.append(n[-24:] + "=" + "/".join(f"{float(v):.2f}" for v in sim.calculate(n, y)))
                except Exception as e:
                    row.append(n + " " + repr(e)[:60])
            L.append(f"{tag} {y} " + " ".join(row))

    show("overlap", Simulation(situation=two({2026: 20000, "2027-01": 20000}, {"2027-06": 8000})), [C], (2026, 2027, 2028))
    ax = {"name": "employment_income", "min": 0, "max": 20000, "count": 3, "period": 2027}
    show("axis pay", Simulation(situation=two({2026: 20000, "2027-01": 20000}, {"2027-06": 8000}, axes=[[ax]])), [C], (2026, 2027, 2028))
    ax2 = {"name": W, "min": 0, "max": 20000, "count": 3, "period": 2027}
    show("axis W27", Simulation(situation=two({2026: 20000}, {"2027-06": 8000}, axes=[[ax2]])), [W, C], (2026, 2027, 2028))
    show("axis W27b", Simulation(situation=two({2026: 20000, 2027: 100}, {"2027-06": 8000}, axes=[[ax2]])), [W, C], (2026, 2027, 2028))
    for region in ("NORTHERN_IRELAND", "WALES"):
        show("trader " + region[:5], Simulation(situation=ni(2019, region)), ["universal_credit", "uc_earned_income"], (2019, 2020, 2021))
        show("pregnant2020 " + region[:5], Simulation(situation=ni(2019, region, **{CONF: {2020: True}})), ["universal_credit", "uc_earned_income"], (2020, 2021))
    for region in ("LONDON", "WALES", "NORTHERN_IRELAND"):
        for profit in (0, -1000, 4000):
            show(f"lodger {region[:5]} {profit}", Simulation(situation=lodger(profit, region)), ["uc_individual_earned_income", "universal_credit", "housing_benefit", "council_tax_benefit"], (2020,))
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
