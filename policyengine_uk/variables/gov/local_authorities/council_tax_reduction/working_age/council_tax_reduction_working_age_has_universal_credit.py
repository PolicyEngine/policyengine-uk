from policyengine_uk.model_api import *


class council_tax_reduction_working_age_has_universal_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a Universal Credit award for working-age council tax reduction"
    documentation = (
        "Whether the applicant or partner has an award of Universal Credit "
        "for working-age Council Tax Reduction in Scotland and Wales. "
        "A household head applying alone can qualify through their own Universal "
        "Credit award. The award is attributed to its single or joint claimants. "
        "Scottish model years before 2022 use the benefit unit's award if its "
        "family applies. A supplied payment counts as an award in every year."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/9",
    )

    def formula(benunit, period, parameters):
        return benunit("council_tax_reduction_universal_credit_award", period)
