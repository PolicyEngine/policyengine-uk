from policyengine_uk.model_api import *


class is_responsible_for_child_or_young_person_for_council_tax_reduction(Variable):
    value_type = bool
    entity = BenUnit
    label = "Responsible for a child or young person for Council Tax Reduction"
    documentation = (
        "Whether the benefit unit contains at least one child or qualifying "
        "young person under its Council Tax Reduction scheme. The model uses "
        "benefit unit membership as evidence that they normally live with "
        "the family. Award formulas handle a household head who applies alone "
        "separately."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/10",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/7",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/8",
    )

    def formula(benunit, period, parameters):
        return benunit.any(
            benunit.members(
                "is_child_or_young_person_for_council_tax_reduction", period
            )
        )
