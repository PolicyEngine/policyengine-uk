from policyengine_uk.model_api import *


class is_housing_benefit_single_claimant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Single claimant for Housing Benefit"
    documentation = (
        "A claimant who has no partner and is not a lone parent. This is "
        "is_single_person, and also a claimant whose only young person is a "
        "care leaver whom Housing Benefit leaves out of the family "
        "(is_care_leaver_outside_housing_benefit_family)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
    )

    def formula(benunit, period, parameters):
        no_longer_lone_parent = benunit("is_lone_parent", period) & ~benunit(
            "is_housing_benefit_lone_parent", period
        )
        return benunit("is_single_person", period) | no_longer_lone_parent
