"""Throwaway: prints the review's homes. Red on purpose."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

FACTS = {
    "esa_contrib_use_assessed_award": True,
    "esa_contrib_assessed_conditions_met": True,
}


def facts(support=0, work=0, assessment=0, pension=None, **more):
    out = {
        **FACTS,
        "esa_contrib_assessed_support_group_weeks": support,
        "esa_contrib_assessed_work_related_group_weeks": work,
        "esa_contrib_assessed_assessment_phase_weeks": assessment,
        **more,
    }
    if pension is not None:
        out["esa_contrib_assessed_weekly_pension"] = pension
    return out


SCOT = {"country": "SCOTLAND", "council_tax": 1500, "savings": 0}
TENANT = {"rent": 12_000, "tenure_type": "RENT_FROM_COUNCIL"}
HOMES = [
    ("1 Scot 2023 work p30 UC", 2023, [dict(age=29, council_tax_benefit_reported=100, private_pension_income=1560, **facts(work=52, pension=30))], {"would_claim_uc": True}, {**SCOT, **TENANT}),
    ("1 Scot 2023 work p30 no UC", 2023, [dict(age=29, council_tax_benefit_reported=100, private_pension_income=1560, **facts(work=52, pension=30))], {"would_claim_uc": False}, {**SCOT, **TENANT}),
    ("1 Scot 2025 work p60 UC", 2025, [dict(age=29, council_tax_benefit_reported=100, private_pension_income=3120, **facts(work=52, pension=60))], {"would_claim_uc": True}, {**SCOT, **TENANT}),
    ("1 Scot 2025 work p60 no UC", 2025, [dict(age=29, council_tax_benefit_reported=100, private_pension_income=3120, **facts(work=52, pension=60))], {"would_claim_uc": False}, {**SCOT, **TENANT}),
    ("1 Scot 2019 support no UC", 2019, [dict(age=50, council_tax_benefit_reported=100, **facts(support=52, pension=0))], {"would_claim_uc": False}, {**SCOT, **TENANT}),
    ("1 Wales 2025 support no UC", 2025, [dict(age=50, council_tax_benefit_reported=100, **facts(support=52, pension=0))], {"would_claim_uc": False}, {**SCOT, **TENANT, "country": "WALES"}),
    ("2 13+39 p160 UC", 2025, [dict(age=50, private_pension_income=8320, **facts(support=39, assessment=13, pension=160))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("2 13+39 p100 pay UC", 2025, [dict(age=50, employment_income=10166, private_pension_income=5200, **facts(support=39, assessment=13, pension=100))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("2 2015 13+39 work UC", 2015, [dict(age=50, **facts(work=39, assessment=13, pension=0))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("2 2026 13+39 UC", 2026, [dict(age=50, **facts(support=39, assessment=13, pension=0))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("3 old pension UC", 2025, [dict(age=50, private_pension_income=0, **facts(support=52, esa_contrib_assessed_weekly_pension={2024: 200}))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("4 2017 13+39 UC", 2017, [dict(age=50, esa_contrib_reported=5213, **facts(support=39, assessment=13, pension=0))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("4 2017 13+39 no UC", 2017, [dict(age=50, esa_contrib_reported=5213, **facts(support=39, assessment=13, pension=0))], {"would_claim_uc": False}, {"country": "ENGLAND", **TENANT}),
    ("4 2017 52 UC", 2017, [dict(age=50, esa_contrib_reported=5701.8, **facts(support=52, pension=0))], {"would_claim_uc": True}, {"country": "ENGLAND", **TENANT}),
    ("5 Kingston work p60", 2025, [dict(age=50, council_tax_benefit_reported=100, private_pension_income=3120, **facts(work=52, pension=60))], {"would_claim_uc": False}, {"country": "ENGLAND", "region": "LONDON", "local_authority": "KINGSTON_UPON_THAMES", "council_tax": 1500, "savings": 0}),
    ("6 direct entry", 2025, [dict(age=50, employment_income=8000, esa_contrib=2000, **facts(support=52, pension=0))], {}, {"country": "ENGLAND"}),
    ("6 carer 2019", 2019, [dict(age=42, care_hours=40, cares_for_severely_disabled_person=True, would_claim_carers_allowance=True, **facts(support=52, pension=0)), dict(age=45, employment_income=14200, hours_worked=1600, working_tax_credit_reported=1), dict(age=7)], {"would_claim_uc": False, "would_claim_WTC": True, "tax_credits_previous_year_income": 14200}, {"country": "ENGLAND"}),
]

ENG = {"country": "ENGLAND", **TENANT}
LONDON = {"country": "ENGLAND", "region": "LONDON", "council_tax": 1500, "savings": 0}
ON_HB = dict(age=50, housing_benefit_reported=1)
HOMES += [
    ("HB 52 support no pension", 2025, [dict(**ON_HB, **facts(support=52, pension=0))], {"would_claim_uc": False}, ENG),
    ("HB 52 work no pension", 2025, [dict(**ON_HB, **facts(work=52, pension=0))], {"would_claim_uc": False}, ENG),
    ("HB 52 support p60", 2025, [dict(**ON_HB, private_pension_income=3120, **facts(support=52, pension=60))], {"would_claim_uc": False}, ENG),
    ("Merton 13+39 p105", 2025, [dict(age=50, council_tax_benefit_reported=100, private_pension_income=5460, **facts(support=39, assessment=13, pension=105))], {"would_claim_uc": False}, {**LONDON, "local_authority": "MERTON"}),
    ("Newham 13+39 p105", 2025, [dict(age=50, council_tax_benefit_reported=100, private_pension_income=5460, **facts(support=39, assessment=13, pension=105))], {"would_claim_uc": False}, {**LONDON, "local_authority": "NEWHAM"}),
    ("Kingston 13+39 p105", 2025, [dict(age=50, council_tax_benefit_reported=100, private_pension_income=5460, **facts(support=39, assessment=13, pension=105))], {"would_claim_uc": False}, {**LONDON, "local_authority": "KINGSTON_UPON_THAMES"}),
    ("Westminster 52 work p60", 2025, [dict(age=50, council_tax_benefit_reported=100, private_pension_income=3120, **facts(work=52, pension=60))], {"would_claim_uc": False}, {**LONDON, "local_authority": "WESTMINSTER"}),
    ("Westminster 52 support", 2025, [dict(age=50, council_tax_benefit_reported=100, **facts(support=52, pension=0))], {"would_claim_uc": False}, {**LONDON, "local_authority": "WESTMINSTER"}),
    ("Scot under 25 assessment p60", 2025, [dict(age=22, council_tax_benefit_reported=100, private_pension_income=3120, **facts(assessment=52, pension=60))], {"would_claim_uc": False}, {**SCOT, **TENANT}),
    ("Scot couple both UC", 2025, [dict(age=50, council_tax_benefit_reported=100, **facts(support=52, pension=0)), dict(age=50, **facts(work=52, pension=0))], {"would_claim_uc": True}, {**SCOT, **TENANT}),
    ("two families UC 13+39", 2025, [dict(age=50, **facts(support=39, assessment=13, pension=0))], {"would_claim_uc": True, "uc_x": 0}, ENG),
    ("p105 52 UC", 2025, [dict(age=50, private_pension_income=5460, **facts(support=52, pension=105))], {"would_claim_uc": True}, ENG),
    ("2015 Scot 35 work UC", 2015, [dict(age=35, **facts(work=52, pension=0))], {"would_claim_uc": True}, {"country": "SCOTLAND", **TENANT}),
    ("2026 52 UC", 2026, [dict(age=50, **facts(support=52, pension=0))], {"would_claim_uc": True}, ENG),
    ("2026 52 UC new claimant", 2026, [dict(age=50, **facts(support=52, pension=0))], {"would_claim_uc": True, "uc_receives_new_claimant_health_element": True}, ENG),
]
SHOWN = [
    "housing_benefit",
    "esa_contrib", "universal_credit", "uc_LCWRA_element", "uc_LCW_element",
    "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction",
    "income_tax", "social_security_income", "carers_allowance",
    "tax_credits_relevant_income", "working_tax_credit",
]


def run(year, people, family, home):
    def dated(inputs):
        return {
            k: v if isinstance(v, dict) else {year: v}
            for k, v in inputs.items()
            if k in system.variables
        }

    names = [f"p{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {n: dated(p) for n, p in zip(names, people)},
            "benunits": {"b": {"members": names, **dated(family)}},
            "households": {"h": {"members": names, **dated(home)}},
        }
    )


def test_print():
    lines = []
    for name, year, people, family, home in HOMES:
        sim = run(year, people, family, home)
        lines.append(name + " | " + " ".join(f"{sum(sim.calculate(v, year)):.2f}" for v in SHOWN))
    pytest.fail("\n".join(["cols " + " ".join(SHOWN), *lines]))
