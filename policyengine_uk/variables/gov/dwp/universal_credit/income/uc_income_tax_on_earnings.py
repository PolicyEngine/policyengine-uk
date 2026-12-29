from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.uc_income_tax import (
    tax_on_trade_from_withdrawn_allowance,
    uc_income_tax_on_earnings_slice,
)


class uc_income_tax_on_earnings(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit deduction for income tax on the person's earnings"
    documentation = (
        "Includes tax on profits from Gift Aid allowance withdrawal. "
        "The annual estimate of income tax attributable to the person's "
        "earnings for Universal Credit, including self-employment. "
        "The earned income calculation can use reported payroll tax for "
        "the employment part. Tax on pensions, State Pension, property, savings and "
        "dividends is not deducted, nor is the High Income Child Benefit "
        "Charge or the pension annual allowance charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 55(5)(b)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 57(2), step 3",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/57",
        ),
        dict(
            title="Income Tax Act 2007 s. 16",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/16",
        ),
    ]

    def formula(person, period, parameters):
        without = assessed_without_carried_interest(
            person, period, "uc_income_tax_on_earnings"
        )
        if without is not None:
            return without
        tax = uc_income_tax_on_earnings_slice(person, period, parameters)
        return tax + tax_on_trade_from_withdrawn_allowance(person, period, parameters)
