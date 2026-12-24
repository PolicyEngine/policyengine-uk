from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence


class guarantee_credit(Variable):
    label = "Guarantee Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/1",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/2",
    )
    documentation = (
        "The guarantee credit element of State Pension Credit. It is part of "
        "State Pension Credit, so it is zero unless the benefit unit meets "
        "the Pension Credit entitlement conditions, including the shared "
        "qualifying-age conditions and any preserved mixed-age-couple saving; "
        "other schemes that passport "
        "on Guarantee Credit read this variable."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        income = benunit("pension_credit_income", period)
        minimum_guarantee = benunit("minimum_guarantee", period)
        eligible = benunit("is_guarantee_credit_eligible", period)
        # Work in whole pence. The income is stored as a 32-bit number, so an
        # income equal to the guarantee can fall a fraction of a penny short of
        # it. A credit of that fraction would passport the family to Housing
        # Benefit and Council Tax Reduction.
        shortfall = whole_pence(minimum_guarantee) - whole_pence(income)
        return max_(0, shortfall) / 100 * eligible
