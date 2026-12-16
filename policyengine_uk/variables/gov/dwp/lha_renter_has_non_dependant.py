from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    other_family_non_dependants,
)


class lha_renter_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "LHA renter has a non-dependant (Universal Credit)"
    documentation = (
        "Whether the renter has a Universal Credit non-dependant within "
        "the benefit unit or from another family counted in this claim. "
        "The test uses the same people as the bedroom calculation. A young "
        "person who qualifies only for Child Benefit can therefore be a "
        "Universal Credit non-dependant. Housing Benefit uses "
        "housing_benefit_has_non_dependant."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        within_benefit_unit = benunit.any(
            person("is_benefit_unit_non_dependant_for_universal_credit", period)
        )
        # UC Regs 2013 Sch 4 para 28(4): "no person is a non-dependant in
        # relation to the renter". The people from other families whom the
        # counting claim treats as its non-dependants are those whose
        # bedrooms LHA_allowed_bedrooms counts in that claim (para 9(1)(c)
        # and 9(2)), so the flag reads the same helper.
        counted = benunit("uc_non_dependants_counted", period)
        non_dependant = other_family_non_dependants(benunit, period)
        other_family = counted * benunit.max(person.household.sum(non_dependant))
        return within_benefit_unit | (other_family > 0)
