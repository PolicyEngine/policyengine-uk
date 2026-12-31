from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount, whole_pence
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.student_income import partners_counted_income
from policyengine_uk.utils.student_parents import (
    ParentsInAnotherFamily,
    is_child_in_own_family,
    parents_home_is_likely,
)
from policyengine_uk.utils.supplied_inputs import supplied_rows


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
        "qualify for support on shared household income split the contribution "
        "(para 10). For a student who began since August "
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
        shares, alone = contribution_shares(person, period, dfe)
        household_income = income_assessed_alone(
            person,
            period,
            parameters,
            person("maintenance_loan_household_income", period),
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


def claims_parents_learning_allowance(person, period):
    """Whether a student qualifies for this grant before any income test."""
    country = person.household("country", period)
    children = person.benunit("parents_learning_allowance_dependent_children", period)
    return (
        (country == country.possible_values.ENGLAND)
        & person("is_parent", period)
        & (children > 0)
        & person("parents_learning_allowance_course_eligible", period)
        & person("would_claim_parents_learning_allowance", period)
    )


def contribution_shares(person, period, dfe, assessed_income=None):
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
    if not np.any(person.benunit.sum(shares_income) > 1):
        return 1, False

    # A placement abroad or a dependent child can qualify without a loan.
    eligible = person("maintenance_loan_eligible", period) | person(
        "travel_grant_eligible", period
    )
    if np.any(shares_income & ~eligible):
        eligible = eligible | claims_parents_learning_allowance(person, period)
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
    alone = shares_income & (person.benunit.sum(shares_income) > 1)
    if np.any(alone):
        alone &= assessed_as_parents(person, period, independent_age, eligible)
        shares_income &= ~alone
    count = person.benunit.sum(shares_income)
    if assessed_income is not None:
        # Travel Grant can have a separate assessment for each partner.
        pence = whole_pence(assessed_income)
        total = person.benunit.sum(where(shares_income, pence, 0))
        shares_income = shares_income & (total == count * pence)
    return where(shares_income, count, 1), alone


def has_parents_elsewhere(person, period, arrangement):
    """Whether to take the entries to mean that a student with a family of
    their own isn't the child of the older couple in the home.

    An income entered for the parents is the way to say so
    (maintenance_loan_living_arrangement), but it's no proof. The couple can be
    the parents all the same, and then LIVING_WITH_PARENTS has to be entered
    too. Nothing entered as £0 can be a blank field of a form, so it needs an
    entry of living away that isn't the form's default.
    """
    name = "maintenance_loan_sponsor_income"
    entered = supplied_rows(person, name, period)
    if not np.any(entered):
        return entered
    amount = person(name, period)
    entered = entered & split_amount_rows(person, name, period, amount)
    located = supplied_rows(person, "maintenance_loan_living_arrangement", period)
    places = arrangement.possible_values
    with_parents = located & (arrangement == places.LIVING_WITH_PARENTS)
    away = located & (arrangement == places.AWAY_IN_LONDON)
    return entered & where(amount > 0, ~with_parents, away)


def assessed_as_parents(person, period, independent_age, eligible):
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
        child &= ~has_parents_elsewhere(person, period, arrangement)
        child &= at_home | parents_home_is_likely(
            person, period, parents, independent_age
        )
        # Map each child back to just the family whose income counts.
        for representative, candidate in parents.families:
            result |= family.any(representative) & person.household.any(
                child & candidate
            )
    return result
