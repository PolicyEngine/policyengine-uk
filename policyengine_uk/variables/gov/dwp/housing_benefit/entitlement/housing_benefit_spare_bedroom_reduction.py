from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.entitlement.housing_benefit_entitlement import (
    awards_with_and_without_size_criteria,
)


class housing_benefit_spare_bedroom_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit spare bedroom reduction"
    documentation = (
        "How much less Housing Benefit is, before the benefit cap, because a "
        "social tenant has a spare bedroom. It is nil where no Housing "
        "Benefit is left."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2006/213/regulation/B13"

    def formula(benunit, period, parameters):
        award = benunit("housing_benefit_entitlement", period)
        reduced, whole = awards_with_and_without_size_criteria(
            benunit, period, parameters
        )
        # An entered or reformed award is short by no more than it falls
        # below the award on the whole rent.
        reduction = min_(whole - reduced, max_(whole - award, 0))
        return where(award > 0, reduction, 0)
