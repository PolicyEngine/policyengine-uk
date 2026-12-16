from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    sum_by_claim,
)


class lha_renter_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "LHA renter has a non-dependant (Universal Credit)"
    documentation = (
        "Whether the renter has a Universal Credit non-dependant, in the "
        "benefit unit or in another family, whom this claim counts (see "
        "uc_non_dependant_claim). The bedroom calculation uses the same "
        "people. A young person who qualifies only for Child Benefit can "
        "therefore be a Universal Credit non-dependant. Housing Benefit uses "
        "housing_benefit_has_non_dependant."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        own = person("is_benefit_unit_non_dependant_for_universal_credit", period)
        # Para 28(4). Include transfers in, and omit transfers out.
        return sum_by_claim(benunit, period, np.ones_like(own), own) > 0
