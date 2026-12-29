from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    applicant_family,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    uses_pre_2022_scottish_ctr,
)


class council_tax_reduction_working_age_has_universal_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a Universal Credit award for working-age council tax reduction"
    documentation = (
        "Whether the applicant or partner has an award of Universal Credit "
        "for working-age Council Tax Reduction in Scotland and Wales. "
        "A household head applying alone can qualify through their own Universal "
        "Credit award. The award is attributed to its single or joint claimants. "
        "Scottish model years before 2022 use modelled entitlement for the "
        "benefit unit's family. An award that student income alone ends still "
        "counts (student_income_ends_uc_award)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
    )

    def formula(benunit, period, parameters):
        return where(
            uses_pre_2022_scottish_ctr(benunit, period, parameters),
            (
                benunit("is_uc_entitled", period)
                | benunit("student_income_ends_uc_award", period)
            )
            & applicant_family(benunit, period),
            benunit("council_tax_reduction_universal_credit_award", period),
        )
