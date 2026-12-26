from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    LOANS_BEGAN,
    on_pension_credit_route,
)


class support_for_mortgage_interest_higher_limit_applies(Variable):
    value_type = bool
    entity = BenUnit
    label = "The higher limit on the mortgage applies for Support for Mortgage Interest"
    documentation = (
        "Whether the loan covers interest on up to £200,000 of debt, not "
        "£100,000. By default it does, except on Pension Credit. Use "
        "support_for_mortgage_interest_higher_limit_override for exceptions. "
        "False before 2018-19, when the loans began."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11",
        "https://www.gov.uk/support-for-mortgage-interest/what-youll-get",
    )

    def formula(benunit, period, parameters):
        if period.start.year < LOANS_BEGAN:
            return benunit.empty_array()
        override = benunit(
            "support_for_mortgage_interest_higher_limit_override", period
        )
        return where(
            override == -1, ~on_pension_credit_route(benunit, period), override == 1
        )
