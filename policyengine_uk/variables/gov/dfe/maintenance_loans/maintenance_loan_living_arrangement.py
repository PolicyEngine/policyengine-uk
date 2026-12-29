from policyengine_uk.model_api import *
from policyengine_uk.utils.student_parents import (
    ParentsInAnotherFamily,
    is_child_in_own_family,
    parents_home_is_likely,
)
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.household.demographic.geography import Region
import numpy as np


class MaintenanceLoanLivingArrangement(Enum):
    LIVING_WITH_PARENTS = "Living with parents"
    AWAY_OUTSIDE_LONDON = "Living away from home and studying outside London"
    AWAY_IN_LONDON = "Living away from home and studying in London"


class maintenance_loan_living_arrangement(Variable):
    value_type = Enum
    possible_values = MaintenanceLoanLivingArrangement
    default_value = MaintenanceLoanLivingArrangement.AWAY_OUTSIDE_LONDON
    entity = Person
    label = "Maintenance loan living arrangement"
    documentation = (
        "Student Finance England living-arrangement category. "
        "By default this is proxied from current household composition and region, "
        "but it can be set explicitly in simulations. A student in England who lives with their parents gets the "
        "at-home category, whatever their age. The parents are the claimants of the student's own family, or of the "
        "one other family in the home with a member at least 15 years older. Enter it where that is wrong or can't be "
        "seen, such as a lone parent who rents privately, a parent more than 50 years older or a partner's parents. An older adult to whom the student "
        "pays rent (rent_paid_as_lodger or rent_paid_as_boarder) is no parent. "
        "An entry of living away changes only the rate. An older couple in the home can still count as the parents: "
        "where they aren't, enter the parents' income as maintenance_loan_sponsor_income too, also when it is nothing. "
        "The entry covers the whole academic year. An entry for one student makes the default of every other "
        "student in the simulation AWAY_OUTSIDE_LONDON, so enter it for all of them."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/90"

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
        # Reg 90(1)(a) names no age, partner, child or tenure.
        independent_age = parameters(
            period
        ).gov.dfe.maintenance_loans.independent_student_age
        parents = ParentsInAnotherFamily(person, period)
        in_england_system = person("maintenance_loan_in_england_system", period)
        living_with_parents_proxy &= ~(in_england_system & parents.found)
        living_with_parents_proxy |= (
            (in_higher_education | person("maintenance_loan_eligible", period))
            & in_england_system
            & np.logical_not(is_household_head)
            & (
                is_child_in_own_family(person, period, independent_age)
                | (
                    person("is_claimant_or_partner", period)
                    & parents_home_is_likely(person, period, parents, independent_age)
                )
            )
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
