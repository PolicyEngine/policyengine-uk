from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
    income_and_margin,
)


def less_excluded_income(benunit, period, parameters, income):
    """Qualifying income in pence: ``income``, also in pence, without the
    sources that Savings Credit leaves out."""
    pc = parameters(period).gov.dwp.pension_credit
    person = benunit.members
    is_claimant_or_partner = person("is_claimant_or_partner", period)
    excluded_income = 0
    for source in pc.savings_credit.excluded_income:
        # Person-level sources count for the claimant and partner only,
        # each floored at nil as pension_credit_income counts them;
        # benefit-unit sources (working tax credit) count once.
        if person.entity.get_variable(source).entity.is_person:
            excluded_income += benunit.sum(
                exact_pence(max_(0, person(source, period))) * is_claimant_or_partner
            )
        else:
            excluded_income += exact_pence(add(benunit, period, [source]))
    return max_(0, income - excluded_income)


def savings_credit_incomes(benunit, period, parameters, *limits):
    """Income and qualifying income in pence, before they are stored, and how
    close to one of ``limits`` they can lie and still count as equal to it."""
    income, margin = income_and_margin(benunit, period, parameters, *limits)
    if replaces_definition(benunit, savings_credit_income, period):
        qualifying = exact_pence(benunit("savings_credit_income", period))
    else:
        qualifying = less_excluded_income(benunit, period, parameters, income)
    return income, qualifying, margin


class savings_credit_income(Variable):
    label = "Income for Savings Credit"
    documentation = (
        "Savings Credit (Pension Credit) excludes certain income sources of "
        "the claimant and partner from the calculation of the amount."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/5",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/9",
    )

    def formula(benunit, period, parameters):
        income = exact_pence(benunit("pension_credit_income", period))
        return less_excluded_income(benunit, period, parameters, income) / 100
