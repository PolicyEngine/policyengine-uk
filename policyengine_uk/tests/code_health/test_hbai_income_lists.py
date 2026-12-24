"""The HBAI lists agree, or each difference is named with its reason.

hbai_household_net_income sums its own list. That list left out both basic
incomes and four student grants that household_benefits and gov_spending
counted, so a reform could show a cost while its payments lifted nobody out of
poverty (#3211).

DWP's income definition counts all state support, "income from educational
grants and scholarships" and the income in kind it names, such as free school
meals and Healthy Start vouchers. It doesn't name each grant. The model counts
a grant when it is normally paid to the student, because the 2008-09
specification of the Family Resources Survey's derived variables adds up the
grants an adult receives directly (TOTGRANT):
https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#income-definition
https://doc.ukdataservice.ac.uk/doc/6523/mrdoc/pdf/frs_2008_09_derived_variables.pdf#page=413
"""

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
)
from policyengine_uk.variables.household.income.household_benefits import (
    HOUSEHOLD_BENEFIT_VARIABLES,
)

HBAI_INCOME = set(HBAI_HOUSEHOLD_NET_INCOME_ADDS)
HBAI_BENEFITS = set(CountryTaxBenefitSystem().variables["hbai_benefits"].adds)
HOUSEHOLD_BENEFITS = set(HOUSEHOLD_BENEFIT_VARIABLES)

MISCELLANEOUS = "HBAI classifies it as miscellaneous income, not state support"
IN_KIND = "a public service in kind, which HBAI's list of income in kind leaves out"
SCOTTISH_CASH = (
    "a cash payment that HBAI income does not count yet; add it to the list "
    "and take it out of here when it does"
)

# Student grants in hbai_benefits that HBAI income leaves out, because they are
# not normally paid to the student.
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

# Entries of HBAI income that household_benefits leaves out.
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

# Terms of household_benefits that HBAI income leaves out.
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


def test_hbai_benefits_outside_hbai_income_are_named():
    assert HBAI_BENEFITS - HBAI_INCOME == set(PAID_TO_OTHERS)


def test_hbai_income_outside_household_benefits_is_named():
    outside = HBAI_INCOME - HOUSEHOLD_BENEFITS
    assert outside == set(NOT_IN_HOUSEHOLD_BENEFITS)


def test_payments_in_hbai_income_but_not_hbai_benefits_are_named():
    outside = (HBAI_INCOME & HOUSEHOLD_BENEFITS) - HBAI_BENEFITS
    assert outside == set(NOT_IN_HBAI_BENEFITS)


def test_household_benefits_outside_hbai_income_are_named():
    outside = HOUSEHOLD_BENEFITS - HBAI_INCOME
    assert outside == set(NOT_IN_HBAI_INCOME)
