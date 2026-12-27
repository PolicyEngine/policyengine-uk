from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    supplied_by,
    supplied_input,
)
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


def inferred_parent_ages(person, period, claimant, age):
    """Age bounds for a student, evaluated in the potential parents' unit."""
    unit = person.benunit
    flagged = person("is_parent", period)
    youngest = unit.min(where(claimant, age, np.inf))
    oldest = unit.max(where(claimant, age, 0))
    mixed = unit.any(claimant & flagged) & unit.any(claimant & ~flagged)
    ambiguous = mixed & (oldest - youngest >= 16)
    # A zero lower bound rules out the whole unit for every student.
    return where(ambiguous, 0, youngest), unit.max(where(claimant, 0, age))


def in_parents_unit(person, period):
    """A child of the unit, with evidence of a parent rather than a flatmate."""
    claimant = person("is_claimant_or_partner", period)
    child = ~claimant & person.benunit.any(claimant)
    if is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        return child
    # Two adults alone may be partners. A third student in a shared
    # flat can also be neither claimant nor partner.
    age = person("age", period)
    youngest, other = inferred_parent_ages(person, period, claimant, age)
    # An older adult, a student and a young child could be a couple
    # with their child. Explicit roles above resolve that ambiguity.
    possible_partner = (person.benunit.sum(claimant) == 1) & (
        person.benunit.min(age) <= age - 15
    )
    return (
        child
        & (person.benunit.nb_persons() > 2)
        & (youngest >= age + 15)
        & (other < age + 15)
        & ~possible_partner
    )


def student_parent_in_family(person, period):
    # A lone parent flag can make the student the inferred partner of a
    # grandparent. Use the two older adults even in that case, but respect
    # explicit couple roles and leave a single possible partner unresolved.
    age = person("age", period)
    unit = person.benunit
    claimant = person("is_claimant_or_partner", period)
    second = person.get_rank(unit, -age) == 1
    grandparents = unit.max(second * age) >= age + 15
    if is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        grandparents = ~claimant & unit.any(claimant)
    return person("is_parent", period) & grandparents & (unit.min(age) <= age - 15)


def may_be_student_child(person, period):
    # A child at least 15 years younger can be the student's or a sibling.
    # Without any is_parent entry the ages can't tell, so keep the old proxy.
    entered = is_supplied_input(
        person, "is_parent", period, person("is_parent", period)
    )
    age = person("age", period)
    return (person.benunit.min(age) <= age - 15) & (not entered)


class maintenance_loan_living_arrangement(Variable):
    value_type = Enum
    possible_values = MaintenanceLoanLivingArrangement
    default_value = MaintenanceLoanLivingArrangement.AWAY_OUTSIDE_LONDON
    entity = Person
    label = "Maintenance loan living arrangement"
    documentation = (
        "Student Finance England living-arrangement category. "
        "The entry covers the whole academic year. If residence changes, "
        "enter the assessed annual maintenance loan directly. Without an entry, "
        "dependent students listed as children in a parent's unit are assumed "
        "at home. Supply is_claimant_or_partner for everyone to distinguish a "
        "lone parent and adult child from partners. Enter is_parent for a student "
        "caring for a child in the parents' unit. Until is_parent is entered for "
        "somebody, a unit with a child at least 15 years younger than the student "
        "keeps the older estimate, as the child can be the student's or a sibling. "
        "Enter maintenance_loan_self_supported for three years of prior "
        "self-support. If the family roles are unclear, enter residence "
        "and assessed household income as well. "
        "For students in their own unit, enter LIVING_WITH_PARENTS each year "
        "if the home is rented, the parents are over 35 years older, or the "
        "student has a partner or child. Otherwise the model estimates residence "
        "from household composition and region. While a dependent student's earnings "
        "count towards assessed income, the previous residence proxy still applies "
        "to them unless assessed household income is supplied."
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
        independent_age = parameters(
            period
        ).gov.dfe.maintenance_loans.independent_student_age
        living_with_parents_proxy |= (
            in_higher_education
            & (person("age", period) < independent_age)
            & ~is_parent
            & in_parents_unit(person, period)
            & ~may_be_student_child(person, period)
            & can_use_parent_evidence(person, period)
        )
        # Schedule 4 paragraph 2(1)(j) and (k): the parents' income doesn't
        # count for these students, so neither age nor pay matters here.
        living_with_parents_proxy |= (
            in_higher_education
            & person("maintenance_loan_in_england_system", period)
            & (
                student_parent_in_family(person, period)
                | (
                    person("maintenance_loan_self_supported", period)
                    & in_parents_unit(person, period)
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
