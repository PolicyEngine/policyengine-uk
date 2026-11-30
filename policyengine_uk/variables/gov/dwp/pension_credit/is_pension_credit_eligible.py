from policyengine_uk.model_api import *


class is_pension_credit_eligible(Variable):
    label = "Eligible for Pension Credit"
    documentation = (
        "The benefit unit meets the Pension Credit age conditions, retains "
        "its pension-age route at legacy benefit closure and meets either "
        "the Guarantee Credit income condition or the Savings Credit test."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/1",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/4",
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
    )

    def formula(benunit, period, parameters):
        is_gc_eligible = benunit("is_guarantee_credit_eligible", period)
        is_sc_eligible = benunit("is_savings_credit_eligible", period)
        # A family that left the pension-age route when DWP moved it to
        # Universal Credit cannot claim Pension Credit as well.
        route = benunit("meets_pension_credit_age_conditions", period) & ~benunit(
            "left_pension_route_at_legacy_closure", period
        )
        return route & (is_gc_eligible | is_sc_eligible)
