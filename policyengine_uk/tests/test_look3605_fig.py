"""Throwaway: the figures in the description."""
from policyengine_uk.tests.test_carers_allowance_supplement import carer, simulate, NO_UC, COUNCIL_TENANT


def test_fig():
    L = []
    c = lambda s, v, y: round(float(s.calculate(v, y)[0]), 2)
    for e in ({"carers_allowance_supplement": 0}, {}):
        s = carer(2018, **e)
        L.append(("2018", c(s, "carers_allowance", 2018), c(s, "carers_allowance_supplement", 2018), c(s, "household_net_income", 2018)))
        for p in ({"employment_income": 10_000}, {"employment_income": 6_000, "private_pension_income": 20_000}, {"private_pension_income": 60_000}):
            s = carer(2025, **p, **e)
            L.append(("2025", *p.values(), c(s, "income_tax", 2025), c(s, "household_net_income", 2025)))
    t = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 9_000, "council_tax": 1_500}
    for y, b in ((2025, "carers_allowance_supplement"), (2026, "scottish_carer_supplement")):
        for e in ({b: 0}, {}):
            s = simulate(y, [([{"age": 70, "state_pension": 0, "private_pension_income": 15_000, **e}], NO_UC, t)])
            L.append((y, c(s, b, y), c(s, "income_tax", y), c(s, "housing_benefit", y)))
    # tax that pay causes: Pension Credit
    for e in ({"carers_allowance_supplement": 0}, {}):
        s = simulate(2025, [([{"age": 70, "state_pension": 0, "private_pension_income": 1_000, "employment_income": 7_800, **e}], NO_UC, t)])
        L.append(("pc wages", c(s, "carers_allowance_supplement", 2025), c(s, "income_tax", 2025), c(s, "pension_credit_income", 2025), c(s, "pension_credit", 2025), c(s, "housing_benefit_applicable_income", 2025)))
    # a carer over the limit: Carer's Allowance priced without the pay
    for e in ({"carers_allowance": 0, "carer_support_payment": 0}, {}):
        for y in (2025,):
            s = simulate(y, [([{"age": 70, "state_pension": 0, "private_pension_income": 9_000, "employment_income": 12_000, "savings_interest_income": 0, **e}], NO_UC, {**t, "rent": 14_000})])
            L.append(("over", c(s, "carer_support_payment", y), c(s, "housing_benefit_applicable_income", y), c(s, "housing_benefit", y), c(s, "pension_credit_income", y), c(s, "council_tax_reduction_applicable_income", y)))
            s = simulate(y, [([{"age": 70, "state_pension": 0, "private_pension_income": 9_000, "self_employment_income": 12_000, "savings_interest_income": 6_000, **e}], NO_UC, {**t, "rent": 14_000})])
            L.append(("over se", c(s, "carer_support_payment", y), c(s, "housing_benefit_applicable_income", y), c(s, "housing_benefit", y), c(s, "pension_credit_income", y), c(s, "council_tax_reduction_applicable_income", y)))
    assert False, "\n" + "\n".join(map(str, L))
