from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    CPS_FULL_TRANSFER,
    CPS_SPLIT_ELECTION,
    cps_income_split_choice,
    income_tax_base,
    personal_reliefs_for_income_tax,
    step_2_reliefs,
    step_3_income,
)


class property_finance_costs_relieved(Variable):
    value_type = float
    entity = Person
    label = "residential property finance costs relieved"
    documentation = (
        "The finance costs on which the tax reduction is given this year: the "
        "lowest of the relievable amount, the property profits, and adjusted "
        "total income (net income other than savings and dividend income, "
        "less the personal and blind person's allowances, with any CPS "
        "Personal Allowance transfer). Nil where the person uses the property "
        "allowance, since that replaces the expenses and cannot be had with "
        "the reduction."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title=(
                "Income Tax (Trading and Other Income) Act 2005, "
                "s. 274AA(2), (3) and (6)"
            ),
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/274AA",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BL",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BL",
        ),
    ]

    def formula(person, period, parameters):
        # Property profits for the year; s. 118 ITA 2007 loss relief, which
        # would come off them first, is not modelled.
        profits = person("taxable_property_income", period)
        # Adjusted total income (s. 274AA(6)): net income (after the Step 2
        # reliefs, such as gifts of shares to charity), less savings and
        # dividend income, less the allowances deducted at Step 3 of ITA 2007
        # s. 23, which are the personal and blind person's allowances. Gift
        # Aid, covenanted payments and pension contributions relieved at
        # source extend the basic rate band instead of reducing net income for
        # this purpose. The CPS calculation uses its modelled Step 3 base,
        # including the reliefs taken through allowances before Step 3.
        deductions = step_2_reliefs(person, period)
        step_3_allowances = personal_reliefs_for_income_tax(person, period)
        net_income = person("net_income", period)
        interest = income_tax_base(person, "taxable_savings_interest_income", period)
        dividends = income_tax_base(person, "taxable_dividend_income", period)
        income = net_income - interest - dividends - deductions
        variables = person.simulation.tax_benefit_system.variables
        uses_cps_income = CPS_FULL_TRANSFER in variables and person(
            CPS_FULL_TRANSFER, period
        )
        if CPS_SPLIT_ELECTION in variables:
            uses_cps_income = uses_cps_income | cps_income_split_choice(person, period)
        if np.any(uses_cps_income):
            income = where(
                uses_cps_income,
                step_3_income(person, period, parameters) - interest - dividends,
                income,
            )
        adjusted_total_income = max_(0, income - step_3_allowances)
        relieved = min_(
            person("property_finance_costs_relievable", period),
            min_(profits, adjusted_total_income),
        )
        return where(person("uses_property_allowance", period), 0, max_(relieved, 0))
