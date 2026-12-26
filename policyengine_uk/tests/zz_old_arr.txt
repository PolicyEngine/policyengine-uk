from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by, supplied_input
from policyengine_uk.variables.household.demographic.geography import Region
import numpy as np


class MaintenanceLoanLivingArrangement(Enum):
    LIVING_WITH_PARENTS = "Living with parents"
    AWAY_OUTSIDE_LONDON = "Living away from home and studying outside London"
    AWAY_IN_LONDON = "Living away from home and studying in London"


def can_use_parent_evidence(person, period):
    # Remove the earnings guard with #3711. While the assessment counts
    # student earnings, lowering the rate can make the error larger.
    england = person("maintenance_loan_in_england_system", period)
    if supplied_input(person, "maintenance_loan_household_income", period) is not None:
        return england
    earnings = (person("taxable_employment_income", period) > 0) | (
        person("taxable_self_employment_income", period) > 0
    )
    return england & ~(earnings & (person("net_income", period) > 0))


class maintenance_loan_living_arrangement(Variable):
    value_type = Enum
    possible_values = MaintenanceLoanLivingArrangement
    default_value = MaintenanceLoanLivingArrangement.AWAY_OUTSIDE_LONDON
    entity = Person
    label = "Maintenance loan living arrangement"
    documentation = (
        "Student Finance England living-arrangement category. "
        "Students listed as children in their parents' benefit unit live at home. "
        "For students in their own unit, enter LIVING_WITH_PARENTS each year "
        "if the home is rented, the parents are over 35 years older, or the "
        "student has a partner or child. Otherwise the model estimates residence "
        "from household composition and region. While student earnings count "
        "towards assessed income, the previous residence proxy still applies "
        "to earners unless assessed household income is supplied."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        in_higher_education = person("maintenance_loan_in_higher_education", period)
        has_sponsor = person("maintenance_loan_has_sponsor", period)
        is_household_head = person("is_resolved_household_head", period)
        is_couple = person.benunit("is_couple", period)
        is_parent = person("is_parent", period)
        # Only a supplied tenure (for this year or carried forward from an
        # earlier one) shows renting; the default tenure is not evidence.
        has_explicit_tenure = supplied_by(person.household, "tenure_type", period)
        is_renting = (
            person.benunit("benunit_is_renting", period)
            if has_explicit_tenure
            else np.zeros_like(has_sponsor, dtype=bool)
        )
        region = person.household("region", period)

        living_with_parents_proxy = (
            in_higher_education
            & has_sponsor
            & np.logical_not(is_household_head)
            & np.logical_not(is_couple)
            & np.logical_not(is_parent)
            & np.logical_not(is_renting)
        )
        # Regulation 90(1)(a). A couple can be the student's parents.
        claimant = person("is_claimant_or_partner", period)
        in_parents_unit = ~claimant & person.benunit.any(claimant)
        living_with_parents_proxy |= (
            in_higher_education
            & in_parents_unit
            & can_use_parent_evidence(person, period)
        )
        away_in_london = region == Region.LONDON

        return select(
            [living_with_parents_proxy, away_in_london],
            [
                MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS,
                MaintenanceLoanLivingArrangement.AWAY_IN_LONDON,
            ],
            default=MaintenanceLoanLivingArrangement.AWAY_OUTSIDE_LONDON,
        )
