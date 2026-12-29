from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.student_income import relatives_income, students_own_income
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    ParentsInAnotherFamily,
    has_unmarried_partner,
    is_child_in_own_family,
    is_parent_in_grandparents_family,
    parents_home_is_likely,
)
from policyengine_uk.utils.supplied_inputs import (
    replaces_definition,
    stored_as_input,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_sponsor_income import (
    maintenance_loan_sponsor_income,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_student_own_pay import (
    STUDENT_EVIDENCE,
)


def income_with_sponsor(person, period, parameters):
    """The family's net income, with an older adult's added for a dependent student.

    A rough estimate that counts the student's own pay. It holds for people who
    are not students in England, and for Childcare Grant.
    """
    sponsor_income = person("maintenance_loan_sponsor_income", period)
    benunit_income = person.benunit.sum(person.benunit.members("net_income", period))
    dependent_student_proxy = person("maintenance_loan_uses_sponsor_income", period)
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
        "for a parent or partner who studies. Loan eligibility stands in for holding a statutory award. "
        "£1,130 comes off for each other child who depends on the "
        "parents, or on the student and partner. An older child without income or in higher education counts. "
        "A student is dependent unless one of the tests the model can see makes them independent "
        "(para 2(1)): aged 25 or over (a), married (b), a care leaver (f), caring for a child (j), "
        "or three years of self-support (k), entered as maintenance_loan_self_supported. "
        "A couple is taken to be married unless is_married is entered, and an entry for one family makes every couple "
        "without one unmarried. An unmarried partner's income counts only for a student of 25 or over. "
        "The parents are the claimants of the student's own family, or of the one other family in the home "
        "with a member at least 15 years older, where the ages show it. Where they don't, a dependent student is "
        "assessed on the whole of their own family's income. Then enter is_claimant_or_partner for everyone in the "
        "simulation (anyone left out counts as no claimant), or the parents' residual income as "
        "maintenance_loan_sponsor_income. An entered zero counts when the parents are found or the student "
        "is entered as LIVING_WITH_PARENTS. Enter LIVING_WITH_PARENTS too where "
        "the model doesn't find the parents in the home, such as a lone parent who rents privately. "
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
        younger_than_claimant = age < family.max(claimant * age)
        dependant = ~claimant & (young | (older & younger_than_claimant))
        # A brother or sister in a family of their own.
        apart = (
            claimant
            & older
            & (family.nb_persons() == 1)
            & (age <= household.max(age) - YOUNGEST_PARENT)
        )

        # Para 2(1): who is a dependent student.
        in_parents_family = is_child_in_own_family(
            person, period, p.independent_student_age
        )
        has_child = is_parent | (claimant & ~in_parents_family & family.any(young))
        married = family("is_couple", period) & family("is_married", period)
        dependent = (
            student
            & (age < p.independent_student_age)
            & ~(claimant & married)
            & ~has_child
            & ~person("maintenance_loan_care_leaver", period)
            & ~self_supported
        )

        # Whose income counts (para 3(2)).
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
        others_counted = counted - claimant * relative
        parents_income = where(
            in_parents_family, others_counted, parents.amount(counted)
        ) - whole_pence(siblings * allowance)
        sponsor_income = whole_pence(person("maintenance_loan_sponsor_income", period))
        if stored_as_input(person, "maintenance_loan_sponsor_income", period):
            # An entry for one student says nothing about another's parents.
            entered = split_amount_rows(
                person, "maintenance_loan_sponsor_income", period, sponsor_income
            )
            parents_income = where(entered, sponsor_income, parents_income)
            sponsor = sponsor | (sponsor_income > 0)
            # A form can send zero for a blank field. Where ages are ambiguous,
            # require both this student's entry and explicit residence at home.
            if stored_as_input(person, "maintenance_loan_living_arrangement", period):
                sponsor |= (
                    entered
                    & (sponsor_income == 0)
                    & (
                        arrangement
                        == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS
                    )
                )
        elif replaces_definition(person, maintenance_loan_sponsor_income, period):
            parents_income = sponsor_income
        # Para 1(1)(i): no partner without marriage under 25.
        has_partner = ~has_unmarried_partner(person, period, p.independent_student_age)
        partner_income = has_partner * others_counted - whole_pence(
            children * allowance
        )
        # Beside the grandparents, the child's other parent is the partner.
        has_child_here = is_parent_in_grandparents_family(person, period)
        partner_beside_grandparents = (has_child_here & has_partner) * (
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
    """Childcare Grant still tests the older estimate against a single limit.

    An assessed income that is entered, or that a reform defines, is used as
    it is. The two other grants apply regulation 47 to dependants' income.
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
    With ``only_child`` it also stays where the family has another child, since
    either may be the student's brother or sister. Nobody enters whose child is
    whose, so anyone at least 15 years younger than the student counts as a
    child, at any age (reg 42(1)(b) has no limit).
    """
    income = household_income_for_dependants_grants(person, period, parameters)
    has_child_here = is_parent_in_grandparents_family(person, period)
    age = person("age", period)
    students_age = person.benunit.max(has_child_here * age)
    child = is_young_dependant(person, period) | (age <= students_age - YOUNGEST_PARENT)
    alone = (
        has_child_here
        & (person.benunit.sum(has_child_here) == 1)
        & ~person.benunit.any(child & (person("net_income", period) > 0))
    )
    if only_child:
        alone &= person.benunit.sum(child) == 1
    return where(alone, person("maintenance_loan_household_income", period), income)
