from policyengine_uk.model_api import *


class is_responsible_for_child_or_young_person_for_council_tax_reduction(Variable):
    value_type = bool
    entity = BenUnit
    label = "Benefit unit includes a child or young person for Council Tax Reduction"
    documentation = (
        "Whether at least one benefit-unit member meets the scheme's child "
        "or young person definition "
        "(is_child_or_young_person_for_council_tax_reduction). The model "
        "uses benefit-unit membership as a proxy for normally living with "
        "the responsible person."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/7",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/7",
    )

    def formula(benunit, period, parameters):
        return benunit.any(
            benunit.members(
                "is_child_or_young_person_for_council_tax_reduction", period
            )
        )
