from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.student_income import relatives_income, students_own_income
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    ParentsInAnotherFamily,
    is_child_in_own_family,
    is_parent_in_grandparents_family,
    parents_home_is_likely,
)
from policyengine_uk.utils.supplied_inputs import replaces_definition, supplied_by
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_sponsor_income import (
    maintenance_loan_sponsor_income,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_student_own_pay import (
    STUDENT_EVIDENCE,
)
import numpy as np


def income_with_sponsor(person, period, parameters):
    """The family's net income, with an older adult's added for a dependent student.

    A rough estimate that counts the student's own pay. It holds for people who
    are not students in England, and for the grants for dependants
    (``household_income_for_dependants_grants``).
    """
    p = parameters(period).gov.dfe.maintenance_loans
    in_higher_education = person("maintenance_loan_in_higher_education", period)
    has_sponsor = person("maintenance_loan_has_sponsor", period)
    sponsor_income = person("maintenance_loan_sponsor_income", period)
    # Sch 4 para 2(1)(a): a student aged 25 or over on the first day of the
    # academic year is independent.
    under_independent_age = person("age", period) < p.independent_student_age
    is_couple = person.benunit("is_couple", period)
    is_household_head = person("is_resolved_household_head", period)
    is_parent = person("is_parent", period)
    is_care_leaver = person("maintenance_loan_care_leaver", period)
    # Only a supplied tenure (for this year or carried forward from an
    # earlier one) shows renting; the default tenure is not evidence.
    has_explicit_tenure = supplied_by(person.household, "tenure_type", period)
    is_renting = (
        person.benunit("benunit_is_renting", period)
        if has_explicit_tenure
        else np.zeros_like(has_sponsor, dtype=bool)
    )
    benunit_income = person.benunit.sum(person.benunit.members("net_income", period))
    dependent_student_proxy = (
        in_higher_education
        & has_sponsor
        & under_independent_age
        & np.logical_not(is_couple)
        & np.logical_not(is_household_head)
        & np.logical_not(is_parent)
        & np.logical_not(is_care_leaver)
        & np.logical_not(is_renting)
    )
    return (
        where(dependent_student_proxy, sponsor_income + benunit_income, benunit_income),
        dependent_student_proxy,
    )


def is_young_dependant(person, period):
    """A child or sixth-former in somebody else's family."""
    return ~person("is_claimant_or_partner", period) & (
        person("is_hbai_dependent_child", period)
        | (
            (person("age", period) < 20)
            & person("is_in_non_advanced_education", period)
        )
    )


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Household income for student finance in England (Education (Student Support) Regulations 2011 Sch 4). "
        "This can be set explicitly in simulations. "
        "It is the student's own income without their pay (maintenance_loan_student_own_pay), plus the income "
        "of the parents of a dependent student or of an independent student's partner. "
        "Each income is before losses and after pension contributions that get tax relief, and £1,130 less "
        "for a parent or partner who is a student. £1,130 comes off for each other child who depends on the "
        "parents, or on the student and partner. An older child without income or in higher education counts. "
        "A student is dependent unless one of the tests the model can see makes them independent "
        "(para 2(1)): aged 25 or over (a), in a couple (a proxy for (b)), a care leaver (f), caring for a child (j), "
        "or three years of self-support (k), entered as maintenance_loan_self_supported. "
        "The parents are the claimants of the student's own family, or of the one other family in the home "
        "with a member at least 15 years older. Where the ages leave it unclear, enter is_claimant_or_partner for "
        "everyone in the simulation: anyone left out counts as no claimant. Enter LIVING_WITH_PARENTS where a lone "
        "parent rents privately. Where two families could be the parents', enter this income and LIVING_WITH_PARENTS. "
        "There maintenance_loan_sponsor_income does nothing in a rented home or for parents more than 35 years older. "
        "The income is the simulated year's: the law counts an earlier year's for parents and partners. "
        "For people who are not students in England it is the family's net income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.maintenance_loans
        allowance = p.household_income.dependent_child_deduction
        estimate, has_older_sponsor = income_with_sponsor(person, period, parameters)
        in_higher_education = person("maintenance_loan_in_higher_education", period)
        student = person("maintenance_loan_in_england_system", period) & (
            add(person, period, STUDENT_EVIDENCE) > 0
        )
        family, household = person.benunit, person.household
        age = person("age", period)
        net_income = person("net_income", period)
        claimant = person("is_claimant_or_partner", period)
        is_parent = person("is_parent", period)
        self_supported = person("maintenance_loan_self_supported", period)

        # Children who depend on the parents, or on the student (para 3(3)).
        # There is no age limit.
        young = is_young_dependant(person, period)
        older = ((net_income == 0) | in_higher_education) & ~is_parent & ~self_supported
        dependant = ~claimant & (young | older)
        # A brother or sister in a family of their own.
        apart = (
            claimant
            & older
            & (family.nb_persons() == 1)
            & (age <= household.max(age) - YOUNGEST_PARENT)
        )

        # Para 2(1): who is a dependent student.
        has_child = is_parent | (claimant & family.any(young))
        dependent = (
            student
            & (age < p.independent_student_age)
            & ~(claimant & family("is_couple", period))
            & ~has_child
            & ~person("maintenance_loan_care_leaver", period)
            & ~self_supported
        )

        # Whose income counts (para 3(2)).
        in_parents_family = is_child_in_own_family(person, period)
        parents = ParentsInAnotherFamily(person, period)
        arrangement = person("maintenance_loan_living_arrangement", period)
        parents_apart = (
            claimant
            & ~in_parents_family
            & parents.found
            & (
                (arrangement == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS)
                | parents_home_is_likely(
                    person, period, parents, p.independent_student_age
                )
            )
        )
        sponsor = claimant & has_older_sponsor & ~parents.found
        relative = relatives_income(person, period, parameters, allowance)
        counted = family.sum(claimant * relative)
        children = family.sum(dependant)
        siblings = (
            where(in_parents_family, children, parents.amount(children))
            + household.sum(apart)
            - parents.amount(apart)
            - (dependant | apart)
        )
        parents_income = where(
            in_parents_family, counted, parents.amount(counted)
        ) - whole_pence(siblings * allowance)
        sponsor_income = whole_pence(person("maintenance_loan_sponsor_income", period))
        if replaces_definition(person, maintenance_loan_sponsor_income, period):
            parents_income = sponsor_income
        partner_income = (
            counted - claimant * relative - whole_pence(children * allowance)
        )
        # Beside the grandparents, the child's other parent is the partner.
        has_child_here = is_parent_in_grandparents_family(person, period)
        partner_beside_grandparents = has_child_here * (
            family.sum(has_child_here * relative) - relative
        )
        rest_of_family = whole_pence(
            family.sum(family.members("net_income", period)) - net_income
        )
        others = select(
            [
                dependent & (in_parents_family | parents_apart),
                dependent & sponsor,
                claimant & ~in_parents_family,
                dependent,
            ],
            [parents_income, sponsor_income, partner_income, rest_of_family],
            # An independent student in the parents' family.
            default=partner_beside_grandparents - whole_pence(is_parent * allowance),
        )
        # Where a dependent student's parents aren't found, the income is
        # short already, so pension contributions don't come off it.
        complete = ~dependent | in_parents_family | parents_apart | sponsor
        own = students_own_income(person, period, parameters, complete)
        return where(student, max_(0, own + others) / 100, estimate)


def household_income_for_dependants_grants(person, period, parameters):
    """The income that three grants are tested on: the Adult Dependants' Grant,
    the Parents' Learning Allowance and the Childcare Grant.

    Regulation 47 reduces them step by step as the income of the partner and
    other dependants rises, and stops them at a limit. The model tests only the
    limit. Without the student's pay, a working student would get a whole grant
    where the law gives part of one, so the older estimate stays until the model
    has the reductions. An assessed income that is entered, or that a reform
    defines, is used as it is.
    """
    if replaces_definition(person, maintenance_loan_household_income, period):
        return person("maintenance_loan_household_income", period)
    return income_with_sponsor(person, period, parameters)[0]


def income_of_student_among_grandparents(person, period, parameters, only_child):
    """``household_income_for_dependants_grants``, without the grandparents'
    income for a student who lives with their child in the grandparents' family.

    Regulation 47 counts neither the grandparents' income nor the student's. It
    counts the partner's and the child's, so the older estimate stays where the
    child's other parent lives there too or a child has income.
    With ``only_child`` it also stays where the family has another child, who may
    be the student's brother or sister.
    """
    income = household_income_for_dependants_grants(person, period, parameters)
    child = is_young_dependant(person, period)
    has_child_here = is_parent_in_grandparents_family(person, period)
    alone = (
        has_child_here
        & (person.benunit.sum(has_child_here) == 1)
        & ~person.benunit.any(child & (person("net_income", period) > 0))
    )
    if only_child:
        alone &= person.benunit.sum(child) == 1
    return where(alone, person("maintenance_loan_household_income", period), income)
