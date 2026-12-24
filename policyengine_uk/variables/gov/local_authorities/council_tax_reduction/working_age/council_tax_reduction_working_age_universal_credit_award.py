from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    universal_credit_award,
)


class council_tax_reduction_working_age_universal_credit_award(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit award for working-age council tax reduction"
    documentation = (
        "The Universal Credit award after any benefit cap reduction and before "
        "deductions from payment, such as advance or third-party deductions. "
        "A positive supplied payment takes precedence over the modelled award. "
        "If cash is zero and the applicant has a modelled UC claim, use the "
        "modelled award after the cap, including zero when the cap exhausts "
        "the award."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
    )

    def formula(benunit, period, parameters):
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        modelled_award = max_(
            0,
            benunit("universal_credit_pre_benefit_cap", period)
            - benunit("uc_benefit_cap_reduction_after_floor", period),
        )
        award = where(
            benunit("universal_credit", period) > 0,
            universal_credit_award(benunit, period),
            modelled_award,
        )
        return has_universal_credit * award
