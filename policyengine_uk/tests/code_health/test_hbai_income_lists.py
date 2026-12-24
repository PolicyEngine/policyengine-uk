"""Each payment on the HBAI lists is named here, and each difference has a reason.

hbai_household_net_income sums its own list. That list left out both basic
incomes and four student grants that household_benefits and gov_spending
counted, so a reform could show a cost while its payments lifted nobody out of
poverty (#3211).

The tests hold three lists to exact sets of names: HBAI income's additions,
hbai_benefits and household_benefits. A payment added to any of them, or taken
off, fails until it is named here with the lists it belongs on.

DWP's income definition counts all state support, "income from educational
grants and scholarships" and the income in kind it names, such as free school
meals and Healthy Start vouchers. It doesn't name each grant. The model counts
a grant when it is normally paid to the student, because the 2008-09
specification of the Family Resources Survey's derived variables adds up the
grants an adult receives directly (TOTGRANT):
https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#income-definition
https://doc.ukdataservice.ac.uk/doc/6523/mrdoc/pdf/frs_2008_09_derived_variables.pdf#page=413
"""

from collections import Counter
from itertools import combinations

import pytest

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
)
from policyengine_uk.variables.household.income.household_benefits import (
    HOUSEHOLD_BENEFIT_VARIABLES,
)

LISTS = {
    "hbai_household_net_income": HBAI_HOUSEHOLD_NET_INCOME_ADDS,
    "hbai_benefits": CountryTaxBenefitSystem().variables["hbai_benefits"].adds,
    "household_benefits": HOUSEHOLD_BENEFIT_VARIABLES,
}

# Benefits and grants on all three lists.
ON_ALL_THREE = {
    "child_benefit",
    "esa_income",
    "esa_contrib",
    "housing_benefit",
    "income_support",
    "jsa_income",
    "jsa_contrib",
    "pension_credit",
    "universal_credit",
    "working_tax_credit",
    "child_tax_credit",
    "tax_credit_covid_support_payment",
    "attendance_allowance",
    "afcs",
    "bsp",
    "war_widows_pension",
    "widowed_parents_allowance",
    "carers_allowance",
    "dla",
    "iidb",
    "incapacity_benefit",
    "pip",
    "adult_disability_payment",
    "child_disability_payment",
    "sda",
    "state_pension",
    "maternity_allowance",
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "ssmg",
    "cost_of_living_support_payment",
    "winter_fuel_allowance",
    "pawhp",
    "tax_free_childcare",
    "parents_learning_allowance",
    "adult_dependants_grant",
    "travel_grant",
    "bursary_fund_16_to_19",
    "healthy_start_vouchers_in_income",
    "best_start_grant",
    "best_start_foods",
    "carer_support_payment",
    "scottish_carer_supplement",
    "armed_forces_independence_payment",
    "scottish_child_payment",
    "basic_income",
    "disability_basic_income",
}

MISCELLANEOUS = "HBAI classifies it as miscellaneous income, not state support"
IN_KIND = "a public service in kind, which HBAI's list of income in kind leaves out"
SCOTTISH_CASH = (
    "a cash payment that HBAI income does not count yet; add it to the list "
    "and take it out of here when it does"
)

# Student grants in hbai_benefits and household_benefits that HBAI income leaves
# out, because they are not normally paid to the student.
PAID_TO_OTHERS = {
    "childcare_grant": (
        "paid into an account that pays the childcare provider: "
        "https://www.gov.uk/childcare-grant/what-youll-get"
    ),
    "disabled_students_allowance": (
        "most payments go to suppliers, and the model doesn't split out the rest: "
        "https://www.gov.uk/disabled-students-allowance-dsa/what-youll-get"
    ),
}

# Payments in HBAI income and household_benefits but not in hbai_benefits.
NOT_IN_HBAI_BENEFITS = {
    "council_tax_benefit": (
        "state support, but hbai_benefits is a plain sum and can't leave it "
        "out when a reform abolishes council tax, as HBAI income does"
    ),
    "education_maintenance_allowance": (
        "HBAI lists education grants separately from state support"
    ),
    "winter_heating_payment": MISCELLANEOUS,
    "energy_bills_rebate": MISCELLANEOUS,
    "household_energy_payment": MISCELLANEOUS,
}

EARNED = "private income from work"
INVESTMENT = "private income from savings, investments or property"
PRIVATE_TRANSFER = "money from a pension scheme, a relative or a former partner"
HBAI_IN_KIND = "in HBAI's own list of income in kind; no benefit pays it as cash"

# Entries of HBAI income alone.
NOT_IN_HOUSEHOLD_BENEFITS = {
    "employment_income": EARNED,
    "self_employment_income": EARNED,
    "miscellaneous_income": "other private income",
    "savings_interest_income": INVESTMENT,
    "other_investment_income": INVESTMENT,
    "tax_free_savings_income": INVESTMENT,
    "individual_savings_account_dividend_income": INVESTMENT,
    "dividend_income": INVESTMENT,
    "property_income_after_finance_costs": INVESTMENT,
    "sublet_income": INVESTMENT,
    "private_pension_income": PRIVATE_TRANSFER,
    "private_transfer_income": PRIVATE_TRANSFER,
    "maintenance_income": PRIVATE_TRANSFER,
    "spousal_maintenance_income": PRIVATE_TRANSFER,
    "free_school_meals": HBAI_IN_KIND,
    "free_school_fruit_veg": HBAI_IN_KIND,
    "free_school_milk": HBAI_IN_KIND,
    "free_tv_licence_value": HBAI_IN_KIND,
    "warm_home_discount": (
        "miscellaneous income in HBAI; energy suppliers fund it, so it is not "
        "government spending on a benefit"
    ),
}

# Terms of household_benefits that HBAI income leaves out. Only the grants in
# PAID_TO_OTHERS are in hbai_benefits.
NOT_IN_HBAI_INCOME = {
    "epg_subsidy": "a subsidy that lowers energy prices, not income",
    "extended_childcare_entitlement": IN_KIND,
    "universal_childcare_entitlement": IN_KIND,
    "targeted_childcare_entitlement": IN_KIND,
    "wales_childcare_offer": IN_KIND,
    "nhs_spending": IN_KIND,
    "dfe_education_spending": IN_KIND,
    "dft_subsidy_spending": IN_KIND,
    "care_to_learn": (
        "the education provider pays the childcare provider, so the young "
        "parent never holds the money"
    ),
    **PAID_TO_OTHERS,
    "child_winter_heating_payment": SCOTTISH_CASH,
    "two_child_limit_payment": SCOTTISH_CASH,
    "scottish_benefit_cap_mitigation": SCOTTISH_CASH,
    "scottish_young_parent_top_up": SCOTTISH_CASH,
}


GROUPS = {
    "ON_ALL_THREE": ON_ALL_THREE,
    "NOT_IN_HBAI_BENEFITS": set(NOT_IN_HBAI_BENEFITS),
    "NOT_IN_HOUSEHOLD_BENEFITS": set(NOT_IN_HOUSEHOLD_BENEFITS),
    "NOT_IN_HBAI_INCOME": set(NOT_IN_HBAI_INCOME),
}

EXPECTED = {
    "hbai_household_net_income": (
        ON_ALL_THREE | set(NOT_IN_HBAI_BENEFITS) | set(NOT_IN_HOUSEHOLD_BENEFITS)
    ),
    "hbai_benefits": ON_ALL_THREE | set(PAID_TO_OTHERS),
    "household_benefits": (
        ON_ALL_THREE | set(NOT_IN_HBAI_BENEFITS) | set(NOT_IN_HBAI_INCOME)
    ),
}


@pytest.mark.parametrize("name", LISTS)
def test_each_list_holds_exactly_the_payments_named_for_it(name):
    actual = set(LISTS[name])
    assert actual == EXPECTED[name], (
        f"{name}: not named here {sorted(actual - EXPECTED[name])}, "
        f"named here but not on the list {sorted(EXPECTED[name] - actual)}"
    )


@pytest.mark.parametrize("name", LISTS)
def test_no_list_counts_a_payment_twice(name):
    repeated = [payment for payment, n in Counter(LISTS[name]).items() if n > 1]
    assert repeated == []


@pytest.mark.parametrize("first, second", list(combinations(GROUPS, 2)))
def test_a_payment_is_named_in_one_group(first, second):
    # So that no reason stays behind when a payment moves to another list.
    assert GROUPS[first] & GROUPS[second] == set()
