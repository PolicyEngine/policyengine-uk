from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.student_income import partners_counted_income
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    ParentsInAnotherFamily,
    is_child_in_own_family,
    is_parent_in_grandparents_family,
    parents_home_is_likely,
)
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.variables.gov.dfe.travel_grant.travel_grant_eligible import (
    qualifies_for_travel_grant,
)


class student_support_contribution(Variable):
    value_type = float
    entity = Person
    label = "Student's contribution from household income"
    documentation = (
        "The contribution that reduces the grants for dependants where the "
        "household income is high: £1 for each complete step of household "
        "income above a threshold, up to a maximum (Education (Student "
        "Support) Regulations 2011 Sch 4 para 9). Household income is the "
        "student's own income other than pay for work, their partner's "
        "residual income, or a dependent student's parents' residual income, "
        "less an amount for each dependent child of the couple, or each other "
        "dependent child of the parents (Sch 4 paras 3 to 6). Partners who both "
        "qualify and are assessed together each pay half their own capped "
        "contribution. Para 10 divides it where the same household income is "
        "used. Where the two assessments differ, the model follows the Student "
        "Loans Company's guidance (Assessing financial entitlement 2025/26, "
        "section 5.5.3), which divides without asking for equal assessments. "
        "For a student who began since August "
        "2016 the law limits this contribution and the one that reduces the "
        "maintenance loan to the maximum together (para 9(1B) and (2)), without "
        "saying which gives way. The model applies the maximum to this one "
        "alone. It reduces Adult Dependants' "
        "Grant first, then Childcare Grant, then Parents' Learning Allowance "
        "except its first £50 (reg 103)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/103",
    )

    def formula_2015(person, period, parameters):
        dfe = parameters(period).gov.dfe
        p = dfe.student_support_contribution
        income = person("maintenance_loan_household_income", period)
        shares, alone = contribution_shares(person, period, dfe)
        household_income = income_assessed_alone(
            person,
            period,
            parameters,
            income,
            alone,
        )
        # Rounding to six places first keeps an exact number of steps from
        # falling a hair short.
        steps = np.floor(
            np.round(max_(0, household_income - p.threshold) / p.income_step, 6)
        )
        return min_(steps, p.maximum) / shares


def income_assessed_alone(person, period, parameters, income, alone, entered=()):
    """Household income without the partner's, for whoever is assessed alone.

    An entered household income stays as it is."""
    income = exact_amount(income)
    if not np.any(alone):
        return income
    for name in ("maintenance_loan_household_income", *entered):
        alone = alone & ~supplied_rows(person, name, period)
    # Take off the very amount that the household income added.
    partner_income = partners_counted_income(person, period, parameters)
    return where(alone, max_(0, income - partner_income), income)


def qualifies_for_parents_learning_allowance(person, period):
    """Whether a student qualifies for this grant before any income test."""
    country = person.household("country", period)
    children = person.benunit("parents_learning_allowance_dependent_children", period)
    return (
        (country == country.possible_values.ENGLAND)
        & person("is_parent", period)
        & (children > 0)
        & person("parents_learning_allowance_course_eligible", period)
    )


def contribution_shares(person, period, dfe):
    """Schedule 4 paragraph 10, using the model's student couple proxy.

    Returns how many share the contribution, and which partners paragraph 3(4)
    assesses without each other's income."""
    in_higher_education = person("maintenance_loan_in_higher_education", period)
    student = in_higher_education & person(
        "student_support_is_claimant_or_partner", period
    )
    independent_age = dfe.maintenance_loans.independent_student_age
    independent = person("age", period) >= independent_age
    shares_income = student & (person.benunit("is_married", period) | independent)
    if not np.any(shares_income):
        return 1, False

    # A placement abroad or a dependent child can qualify without a loan.
    eligible = person("maintenance_loan_eligible", period) | person(
        "travel_grant_eligible", period
    )
    if np.any(shares_income & ~eligible):
        declined = ~person("would_claim_travel_grant", period)
        eligible |= (
            shares_income & declined & qualifies_for_travel_grant(person, period)
        )
        eligible |= qualifies_for_parents_learning_allowance(person, period)
    if np.any(in_higher_education & ~eligible):
        # An entry in another household must not veto the usual eligibility
        # of a student whose own household gave no answer, the child included.
        given = supplied_rows(person, "maintenance_loan_eligible", period)
        eligible = eligible | (
            ~given
            & person("maintenance_loan_in_england_system", period)
            & (person("age", period) >= 18)
            & in_higher_education
        )
    shares_income = shares_income & eligible
    # Paragraph 3(4) depends on the child's award, even when the partner
    # has no award of their own. Only paragraph 10 needs two qualifiers.
    alone = shares_income & assessed_as_parents(
        person, period, independent_age, eligible, shares_income
    )
    if np.any(alone):
        # In the grandparents' family a student too old to be this parent's
        # child is a brother or sister, whose award is no reason to separate.
        age = person("age", period)
        student_child = eligible & in_higher_education & ~person("is_parent", period)
        youngest = person.benunit.min(where(student_child, age, np.inf))
        alone &= ~is_parent_in_grandparents_family(person, period) | (
            youngest <= age - YOUNGEST_PARENT
        )
    shares_income &= ~alone
    count = person.benunit.sum(shares_income)
    return where(shares_income, count, 1), alone


def has_parents_elsewhere(person, period, arrangement, one_qualifier):
    """Whether to take the entries to mean that a student with a family of
    their own isn't the child of the older couple in the home.

    Require both parental income and an entry of living away. With one
    qualifying partner, zero income counts even outside London. With two,
    treat that combination as possible form defaults.
    """
    name = "maintenance_loan_sponsor_income"
    entered = supplied_rows(person, name, period)
    if not np.any(entered):
        return entered
    amount = person(name, period)
    entered = entered & split_amount_rows(person, name, period, amount)
    located = supplied_rows(person, "maintenance_loan_living_arrangement", period)
    places = arrangement.possible_values
    away = arrangement != places.LIVING_WITH_PARENTS
    return (
        entered
        & located
        & away
        & (one_qualifier | (amount > 0) | (arrangement == places.AWAY_IN_LONDON))
    )


def assessed_as_parents(person, period, independent_age, eligible, shares_income):
    """Paragraph 3(4) separates parents whose child has a parent-assessed award."""
    family = person.benunit
    claimant = person("is_claimant_or_partner", period)
    dependent = (
        eligible
        & (person("age", period) < independent_age)
        & ~(claimant & family("is_married", period) & family("is_couple", period))
        & ~person("is_parent", period)
        & ~person("maintenance_loan_self_supported", period)
        & ~person("maintenance_loan_care_leaver", period)
    )
    if not np.any(dependent):
        return np.zeros_like(dependent)
    here = is_child_in_own_family(person, period, independent_age)
    result = family.any(dependent & here)
    if np.any(dependent & claimant & ~here):
        parents = ParentsInAnotherFamily(person, period)
        arrangement = person("maintenance_loan_living_arrangement", period)
        at_home = arrangement == arrangement.possible_values.LIVING_WITH_PARENTS
        child = dependent & claimant & ~here & parents.found
        one_qualifier = parents.amount(family.sum(shares_income)) == 1
        child &= ~has_parents_elsewhere(person, period, arrangement, one_qualifier)
        child &= at_home | parents_home_is_likely(
            person, period, parents, independent_age
        )
        # Map each child back to just the family whose income counts.
        for representative, candidate in parents.families:
            result |= family.any(representative) & person.household.any(
                child & candidate
            )
    return result
