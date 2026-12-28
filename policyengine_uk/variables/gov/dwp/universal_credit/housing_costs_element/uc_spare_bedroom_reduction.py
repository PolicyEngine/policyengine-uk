from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.uc_housing_costs_element import (
    elements_with_and_without_size_criteria,
)


class uc_spare_bedroom_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit spare bedroom reduction"
    documentation = (
        "How much less the Universal Credit housing costs element is because "
        "a social tenant has a spare bedroom. It is nil where nothing is left "
        "of the element. The award falls by less where income or the benefit "
        "cap would have taken some of this anyway."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36"

    def formula(benunit, period, parameters):
        element = benunit("uc_housing_costs_element", period)
        reduced, whole = elements_with_and_without_size_criteria(
            benunit, period, parameters
        )
        # An entered or reformed element is short by no more than it falls
        # below the element on the whole rent.
        reduction = min_(whole - reduced, max_(whole - element, 0))
        return where(element > 0, reduction, 0)
