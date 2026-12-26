from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import (
    in_northern_ireland,
    total_above_nil,
)


class carers_allowance_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Personal benefits that overlap with Carer's Allowance"
    documentation = (
        "Other personal benefits by which regulation 12 of the Social Security "
        "(Overlapping Benefits) Regulations 1979 reduces Carer's Allowance. In "
        "Northern Ireland a war widow's pension is left out until the text of "
        "its own 1979 Regulations can be read (issue #3426)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
    )

    def formula(person, period, parameters):
        benefits = parameters(period).gov.dwp.carers_allowance.overlapping_benefits
        without_war_pension = [
            name for name in benefits if name != "war_widows_pension"
        ]
        return where(
            in_northern_ireland(person, period),
            total_above_nil(person, period, without_war_pension),
            total_above_nil(person, period, benefits),
        )
