from policyengine_uk.model_api import *
import datetime
import numpy as np


HBAI_HOUSEHOLD_NET_INCOME_ADDS = [
    "employment_income",
    "self_employment_income",
    "savings_interest_income",
    # National Savings, gilt and other securities interest, which income
    # tax charges as savings income (taxable_savings_interest_income).
    "other_investment_income",
    "tax_free_savings_income",
    "individual_savings_account_dividend_income",
    "dividend_income",
    "miscellaneous_income",
    # Landlords' profit after mortgage interest: HBAI uses FRS rent from
    # property, reported after the mortgage payments and loan interest on
    # show card K6. property_income is before those finance costs.
    "property_income_after_finance_costs",
    "sublet_income",
    "private_pension_income",
    "private_transfer_income",
    "maintenance_income",
    "spousal_maintenance_income",
    "free_school_meals",
    "free_school_fruit_veg",
    "free_school_milk",
    "free_tv_licence_value",
    "child_benefit",
    "council_tax_benefit",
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
    # State-cash inclusion follows DWP's general HBAI income definition;
    # payment-specific survey imputation and weekly allocation are not verified.
    # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2022/households-below-average-income-series-quality-and-methodology-information-report-fye-2022#income-definition
    "tax_credit_covid_support_payment",
    # HBAI includes education grants separately from state support.
    "education_maintenance_allowance",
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
    # Reference for tax-free-childcare: https://assets.publishing.service.gov.uk/media/5e7b191886650c744175d08b/households-below-average-income-1994-1995-2018-2019.pdf
    "tax_free_childcare",
    "healthy_start_vouchers_in_income",
    "best_start_grant",
    "best_start_foods",
    "scottish_child_payment",
    "carer_support_payment",
    "scottish_carer_supplement",
    # HBAI classifies the Warm Home Discount as miscellaneous income:
    # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025
    "warm_home_discount",
    # HBAI also counts the Scottish Winter Heating Payment as miscellaneous income.
    "winter_heating_payment",
    # HBAI classifies the £400 Energy Bills Support Scheme (£600 in Northern
    # Ireland) and the £150 Council Tax Rebate as miscellaneous income, not
    # state support. DWP imputes receipt, since the FRS did not ask about
    # them, so no FRS income field behind miscellaneous_income holds them.
    # HBAI counts the whole credit in FYE 2023; the model sums it by
    # calendar year here as in household net income (see
    # docs/book/programs/gov/treasury/cost-of-living-payments.md):
    # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2023/households-below-average-income-series-quality-and-methodology-information-report-fye-2023
    "energy_bills_rebate",
    # HBAI counted the 2022 £150 Council Tax Rebate and the Energy Bills
    # Support Scheme as miscellaneous income (HBAI quality and methodology
    # report FYE 2023). The Household Energy Payment is the same kind of
    # one-off support to the same council tax bands, so it counts too.
    "household_energy_payment",
    # HBAI includes all benefits in state support. MOD identifies AFIP as a
    # benefit paid by DWP, so its reported cash belongs in this aggregate:
    # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#income-definition
    # https://questions-statements.parliament.uk/written-questions/detail/2025-06-30/63965
    "armed_forces_independence_payment",
    # HBAI counts "income from educational grants and scholarships", and the
    # FRS adds up the grants a student receives directly (its derived
    # variable TOTGRANT). These four are paid to the student. The Childcare
    # Grant and most of Disabled Students' Allowance go to providers and
    # suppliers instead, so both stay out.
    # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#income-definition
    # https://doc.ukdataservice.ac.uk/doc/6523/mrdoc/pdf/frs_2008_09_derived_variables.pdf#page=413
    # https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024-25_question_instructions_final.pdf#page=154
    "parents_learning_allowance",
    "adult_dependants_grant",
    "travel_grant",
    "bursary_fund_16_to_19",
    # A basic income is a benefit, and HBAI counts all benefits. Both are
    # zero unless a reform sets their amounts.
    "basic_income",
    "disability_basic_income",
    # The Family Resources Survey behind HBAI lists the Child Winter Heating
    # Payment among benefits (its benefit code 63), and HBAI counts all
    # benefits. Of the Scottish heating payments, HBAI puts only the Winter
    # Heating Payment in miscellaneous income.
    # https://www.gov.uk/government/statistics/family-resources-survey-financial-year-2024-to-2025/family-resources-survey-background-information-and-methodology
    "child_winter_heating_payment",
    # Three Scottish payments that are zero unless a reform makes them. The
    # first and last top up Universal Credit, as the Scottish Child Payment
    # does (Social Security (Scotland) Act 2018 s. 79). The other is a
    # Discretionary Housing Payment (s. 88), which replaces housing support
    # lost to the benefit cap. HBAI counts housing support as income.
    "two_child_limit_payment",
    "scottish_benefit_cap_mitigation",
    "scottish_young_parent_top_up",
]

HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS = [
    "council_tax",
    "scottish_high_value_council_tax",
    "domestic_rates",
    "income_tax",
    "isa_cash_interest_flat_rate_charge",
    "national_insurance",
    "student_loan_repayments",
    # Self-employment losses count as negative income in HBAI.
    "trading_loss",
    "employee_pension_contributions",
    "personal_pension_contributions",
    "maintenance_expenses",
    "external_child_payments",
    "LVT",
]


class hbai_household_net_income(Variable):
    value_type = float
    entity = Household
    label = "Household net income (HBAI definition)"
    documentation = (
        "Disposable income for the household before housing costs, following "
        "the definition used for official poverty statistics. As in HBAI, a "
        'negative income is reset to zero ("Negative incomes BHC are reset to '
        'zero"), so this is never negative; the figure before the reset is '
        "hbai_household_net_income_before_reset_to_zero. Income after housing "
        "costs is derived from this reset figure and can be negative."
    )
    unit = GBP
    definition_period = YEAR
    reference = "https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025#negative-incomes"

    def formula(household, period, parameters):
        return max_(
            0, household("hbai_household_net_income_before_reset_to_zero", period)
        )


class real_hbai_household_net_income(Variable):
    label = "real household net income (HBAI definition)"
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(household, period, parameters):
        return household("hbai_household_net_income", period) * household(
            "inflation_adjustment", period
        )
