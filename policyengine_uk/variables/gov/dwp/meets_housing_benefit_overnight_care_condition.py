from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.meets_lha_overnight_care_condition import (
    receives_overnight_care_benefit,
)


class meets_housing_benefit_overnight_care_condition(Variable):
    value_type = bool
    entity = Person
    label = "Requires overnight care for Housing Benefit"
    documentation = (
        "Whether the person receives a qualifying disability benefit or the "
        "authority accepts other evidence of their need for overnight care, "
        "and non-resident carers regularly stay to provide that care with "
        "use of an additional bedroom."
    )
    definition_period = YEAR
    defined_for = "has_non_resident_overnight_carer"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )

    def formula(person, period, parameters):
        receives_benefit = receives_overnight_care_benefit(
            person, period, parameters(period).gov
        )
        accepted_evidence = person(
            "housing_benefit_overnight_care_evidence_accepted", period
        )
        return (receives_benefit | accepted_evidence) & person(
            "housing_benefit_overnight_carer_has_bedroom", period
        )
