import pytest
from policyengine_uk import Simulation

NAMES = ("total_income", "adjusted_net_income", "personal_allowance", "taxable_income",
         "earned_taxable_income", "income_tax_pre_charges", "ni_class_4", "ni_class_1_employee",
         "housing_benefit_applicable_income", "housing_benefit_applicable_amount",
         "pension_credit_income", "child_benefit", "carried_interest_profits",
         "self_employed_NI_exempt", "marriage_allowance", "claims_universal_credit",
         "tax_credits_applicable_income", "CB_HITC", "council_tax_reduction")


def test_old_years():
    for year in (2012, 2014):
        for who, facts in (("worker", {"age": 40, "self_employment_income": 30000}),
                           ("pensioner", {"age": 72, "private_pension_income": 13000})):
            sim = Simulation(situation={
                "people": {"p": {k: {year: v} for k, v in facts.items()}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "rent": {year: 6000}}},
            })
            for name in NAMES:
                try:
                    got = round(float(sim.calculate(name, year)[0]), 2)
                except Exception as e:
                    got = f"{type(e).__name__}: {str(e)[:90]}"
                print("ROW", year, who, name, got)
    pytest.fail("printed on purpose")
