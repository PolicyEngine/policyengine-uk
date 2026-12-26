"""Throwaway table for a reading of #3291. Not for merging."""
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

CONF = "uc_is_in_pregnancy_or_post_confinement_period"


def home(people, y, region, ct=0, rent=0, extra=None):
    adults = list(people)
    return Simulation(situation={
        "people": {k: {n: (v if isinstance(v, dict) else {y: v}) for n, v in p.items()} for k, p in people.items()},
        "benunits": {"b": {"members": adults, "would_claim_uc": {y: True}, **(extra or {})}},
        "households": {"h": {"members": adults, "region": {y: region}, "council_tax": {y: ct}, "rent": {y: rent}}},
    })


def get(sim, name, y):
    if name not in system.variables:
        return "-"
    return "/".join(f"{float(v):.2f}" for v in sim.calculate(name, y))


def trader(profit=4000, age=25, hours=1900, **k):
    return {"age": age, "self_employment_income": profit, "hours_worked": hours, "employment_status": "FT_SELF_EMPLOYED", **k}


OUT = ["uc_mif_applies", "uc_expected_hours", "uc_minimum_income_floor_gross", "uc_minimum_income_floor", "uc_individual_earned_income_before_mif",
       "uc_individual_earned_income", "uc_mif_suspended_share", "uc_earned_income_before_work_allowance", "uc_work_allowance", "uc_maximum_amount",
       "universal_credit", "scottish_child_payment", "council_tax_benefit", "household_net_income"]


def test_couple():
    lines = [" | ".join(["case", "year", *[o.replace("uc_", "")[:16] for o in OUT]])]
    worker = {"age": 25, "employment_income": 10000, "hours_worked": 1000}
    kid = {"age": 8, "would_claim_scp": True}
    y = 2026
    cases = {
        "A pregnant once": ({"a": trader(**{CONF: True}), "p": worker, "c": kid}, 0),
        "B never": ({"a": trader(), "p": worker, "c": kid}, 0),
        "B2 entered False 27": ({"a": trader(**{CONF: {2026: True, 2027: False}}), "p": worker, "c": kid}, 0),
        "C once, she is carer": ({"a": trader(**{CONF: True, "uc_is_responsible_carer": True}), "p": {**worker, "uc_is_responsible_carer": False}, "c": kid}, 0),
        "D both trade 4000": ({"a": trader(**{CONF: True}), "p": trader(), "c": kid}, 0),
        "E once, rent 9600": ({"a": trader(**{CONF: True}), "p": worker, "c": kid}, 9600),
        "F once, startup": ({"a": trader(**{CONF: True, "uc_is_in_startup_period": True}), "p": worker, "c": kid}, 0),
        "G once, no hours": ({"a": {"age": 25, "self_employment_income": 4000, CONF: True}, "p": {"age": 25, "employment_income": 10000}, "c": kid}, 0),
    }
    for name, (people, rent) in cases.items():
        sim = home(people, y, "SCOTLAND", 1000, rent)
        for year in (2026, 2027):
            lines.append(" | ".join([name, str(year), *[get(sim, o, year) for o in OUT]])[:395])
    pytest.fail("\n".join(lines), pytrace=False)


def test_suspension():
    cols = ["uc_mif_suspended_share", "uc_individual_earned_income_before_mif", "uc_individual_earned_income", "uc_earned_income_before_work_allowance", "uc_maximum_amount",
            "universal_credit", "council_tax_reduction_working_age_earned_income", "council_tax_reduction_applicable_income", "council_tax_benefit", "household_net_income"]
    lines = [" | ".join(["home", "nation", "year", *[c[-22:] for c in cols]])]
    for region in ("WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON"):
        for name, people in {
            "single19": {"a": trader(age=19)},
            "single30": {"a": trader(age=30)},
            "lone+2": {"a": trader(age=30), "c": {"age": 4}, "d": {"age": 6}},
            "couple+2": {"a": trader(age=30), "p": {"age": 30}, "c": {"age": 1}, "d": {"age": 6}},
        }.items():
            for year in (2019, 2020, 2021, 2022) if region == "WALES" else (2020,):
                sim = home(people, year, region, 1500, 6000)
                lines.append(" | ".join([name, region[:5], str(year), *[get(sim, c, year) for c in cols]])[:395])
    pytest.fail("\n".join(lines), pytrace=False)
