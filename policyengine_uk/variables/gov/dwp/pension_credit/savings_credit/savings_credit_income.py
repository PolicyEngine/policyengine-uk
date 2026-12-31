from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
    exact_pence,
)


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
        guarantee_credit_income = benunit("pension_credit_income", period)
        excluded = excluded_income(benunit, period, parameters)
        return max_(0, guarantee_credit_income - excluded)


def excluded_income(benunit, period, parameters, *, in_pence=False):
    pc = parameters(period).gov.dwp.pension_credit
    person = benunit.members
    total = 0
    for source in pc.savings_credit.excluded_income:
        # Count only the claimant and partner, flooring each source at nil.
        # Benefit-unit sources (working tax credit) count once.
        if person.entity.get_variable(source).entity.is_person:
            amount = max_(0, person(source, period)) * person(
                "is_claimant_or_partner", period
            )
            total += benunit.sum(exact_pence(amount) if in_pence else amount)
        else:
            amount = add(benunit, period, [source])
            total += exact_pence(amount) if in_pence else amount
    return total
