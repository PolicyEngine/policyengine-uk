from policyengine_uk.model_api import *


class is_housing_benefit_lone_parent(Variable):
    value_type = bool
    entity = BenUnit
    label = "Lone parent for Housing Benefit"
    documentation = (
        "A claimant with no partner who is responsible for a child or young "
        "person in the Housing Benefit family. This is is_lone_parent, unless "
        "the family has a care leaver whom Housing Benefit leaves out "
        "(is_care_leaver_outside_housing_benefit_family)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
    )

    def formula(benunit, period, parameters):
        lone_parent = benunit("is_lone_parent", period)
        person = benunit.members
        left_out = benunit.any(
            person("is_care_leaver_outside_housing_benefit_family", period)
        )
        responsible = benunit.any(
            person("is_child_or_young_person_for_housing_benefit", period)
        )
        return lone_parent & (~left_out | responsible)
