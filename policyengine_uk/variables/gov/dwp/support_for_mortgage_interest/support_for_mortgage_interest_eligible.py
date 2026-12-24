from policyengine_uk.model_api import *


class support_for_mortgage_interest_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Eligible for a Support for Mortgage Interest loan"
    documentation = (
        "Whether the family could get a Support for Mortgage Interest loan in "
        "the year: they owe money on their home, are entitled to a qualifying "
        "benefit (Universal Credit, Pension Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance) for longer than the waiting period, and have something left "
        "to pay after the deductions. A family that gets no Pension Credit only "
        "because its income equals the minimum guarantee, or is above it by less "
        "than the loan, counts too. Payment also needs a signed loan agreement "
        "and a charge on the home."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/5",
        "https://www.gov.uk/support-for-mortgage-interest/eligibility",
    )

    def formula(benunit, period, parameters):
        # Less than half a penny left over is rounding, not a loan.
        return benunit("support_for_mortgage_interest_loan", period) >= 0.005
