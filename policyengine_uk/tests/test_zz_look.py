import numpy as np
import pytest
from policyengine_uk import Simulation

NED = dict(current_education="NOT_IN_EDUCATION")
WORK = dict(employment_income=28_080, weekly_hours=40, **NED)
IDLE = dict(weekly_hours=0, **NED)
C, N = dict(is_claimant_or_partner=True), dict(is_claimant_or_partner=False)
PATIENT, VISITOR, AWAY = "is_hospital_patient_for_over_52_weeks", "has_normal_home_elsewhere", "is_away_on_armed_forces_operations"


def run(units, year, outputs, rent=6_000, reform=None, **home):
    y = lambda d: {k: v if isinstance(v, dict) else {year: v} for k, v in d.items()}
    people = {k: y(v) for u in units.values() for k, v in u[0].items()}
    s = Simulation(situation=dict(
        people=people, benunits={k: dict(members=list(u[0]), **y(u[1])) for k, u in units.items()},
        households=dict(h=dict(members=list(people), **y(dict(region="SOUTH_EAST", brma="MAIDSTONE", tenure_type="RENT_PRIVATELY", rent=rent, savings=0) | home)))), reform=reform)
    return [round(float(s.calculate(v, year)[0]), 2) for v in outputs]


def uc_home(year=2026, rent=6_000, renter=62, **others):
    units = {"r": (dict(r=dict(age=renter, is_household_head=True, **IDLE, **C)), dict(would_claim_uc=True, claims_all_entitled_benefits=False))}
    for k, members in others.items():
        units[k] = (members, dict(would_claim_uc=False, claims_all_entitled_benefits=False))
    return run(units, year, ["LHA_allowed_bedrooms", "uc_non_dep_deductions", "uc_housing_costs_element", "universal_credit"], rent=rent)


def test_reports():
    son = dict(age=40, **WORK, **C)
    got = {
        "3258 off": uc_home(s=dict(s=son)),
        "3258 on": uc_home(s=dict(s=son | {PATIENT: True})),
        "3258 grandchild": uc_home(rent=13_000, s=dict(s=son | {PATIENT: True}, g=dict(age=8, **N))),
        "3258 foster": uc_home(rent=13_000, s=dict(s=son, g=dict(age=17, is_child_or_young_person_placed_with_family=True, **IDLE, **N, **{PATIENT: True}))),
        "2004 visitor and child": uc_home(rent=15_000, s=dict(s=son | {VISITOR: True}, g=dict(age=8, **N, **{VISITOR: True}))),
        "both flags": uc_home(s=dict(s=son | {VISITOR: True, PATIENT: True, AWAY: True})),
    }
    want = {
        "3258 off": [2, 1158.6, 4841.4, 9940.2],
        "3258 on": [1, 0, 6000, 11098.8],
        "3258 grandchild": [2, 0, 10860, 14753],
        "3258 foster": [2, 1158.6, 9701.4, 14753],
        "2004 visitor and child": [1, 0, 9000, 14098.8],
        "both flags": [1, 0, 6000, 11098.8],
    }
    assert {k: v for k, v in got.items() if not np.allclose(v, want[k], atol=0.02)} == {}


@pytest.mark.parametrize("flag", [PATIENT, VISITOR, AWAY])
def test_partner_who_stays(flag):
    hb = dict(housing_benefit_eligible=True, would_claim_housing_benefit=True, housing_benefit_applicable_amount=0, housing_benefit_applicable_income=0)
    units = {"r": (dict(r=dict(age=70, is_household_head=True, **C)), hb),
             "s": (dict(s=dict(age=40, **WORK, **C, **{flag: True}), p=dict(age=39, employment_income=15_600, weekly_hours=30, **NED, **C)),
                   dict(would_claim_uc=False, universal_credit_pre_benefit_cap=0, is_couple=True))}
    # 840 a week together: 131.45 x 52
    assert run(units, 2026, ["housing_benefit_non_dep_deductions"]) == [6_835.4]


@pytest.mark.parametrize("region, brma", [("SOUTH_EAST", "MAIDSTONE"), ("NORTHERN_IRELAND", "BELFAST"), ("SCOTLAND", "GREATER_GLASGOW"), ("WALES", "CARDIFF")])
@pytest.mark.parametrize("reform", [None, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 20_000}])
@pytest.mark.parametrize("renter, son, phase, award, exempt", [
    (45, 22, True, 3_010.8, True), (70, 24, True, 3_010.8, True), (45, 25, True, 3_010.8, False), (45, 22, False, 3_010.8, False),
    (45, 22, True, 0, False), (45, 22, {2017: True}, 3_010.8, False), (45, 22, {2017: True, 2018: False}, 3_010.8, False),
])
def test_phase(region, brma, reform, renter, son, phase, award, exempt):
    hb = dict(housing_benefit_eligible=True, would_claim_housing_benefit=True, housing_benefit_applicable_amount=0, housing_benefit_applicable_income=0, would_claim_uc=False, universal_credit_pre_benefit_cap=0)
    units = {"r": (dict(r=dict(age=renter, is_household_head=True, **IDLE)), hb),
             "s": (dict(s=dict(age=son, esa_income_reported=award, esa_includes_support_component=False, is_in_esa_assessment_phase=phase, **IDLE)),
                   dict(would_claim_uc=False, universal_credit_pre_benefit_cap=0))}
    out = run(units, 2018, ["housing_benefit_non_dep_deductions", "housing_benefit"], rent=5_000, reform=reform, region=region, brma=brma, tenure_type="RENT_FROM_COUNCIL")
    deduction = 0 if exempt else 793
    assert out == [deduction, 5_000 - deduction]


def test_2004_worked_household():
    hb = dict(housing_benefit_eligible=True, would_claim_housing_benefit=True)
    for flag, want in [(False, [6_232.2, 2_087.8, 691.6]), (True, [0, 8_320, 0])]:
        units = {"r": (dict(r=dict(age=70, is_household_head=True, **C)), hb),
                 "d": (dict(d=dict(age=40, employment_income=31_200, weekly_hours=40, **NED, **C, **{VISITOR: flag})), dict(would_claim_uc=False, universal_credit_pre_benefit_cap=0))}
        got = run(units, 2026, ["housing_benefit_non_dep_deductions", "housing_benefit", "council_tax_reduction_non_dep_deductions", "guarantee_credit"], rent=8_320, council_tax=2_000, local_authority="MAIDSTONE", country="ENGLAND")
        assert got[3] > 0 and np.allclose(got[:3], want, atol=0.02), got
