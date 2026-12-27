from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    supplied_by,
    supplied_input,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    MaintenanceLoanLivingArrangement,
    can_use_parent_evidence,
    in_parents_unit,
    inferred_parent_ages,
    may_be_student_child,
    student_parent_in_family,
)
import numpy as np


def parental_taxable_income(person, period, net):
    # Schedule 4 para 1(o) uses Step 1 income, before general loss relief.
    # Keep explicit income assessments. For entered reference-year wages,
    # undo the model's projected pay cut for the salary sacrifice cap.
    if (
        is_supplied_input(person, "net_income", period, net)
        or supplied_input(person, "adjusted_net_income", period) is not None
    ):
        return net
    income = person("net_income_before_trade_loss_relief", period)
    pay = person("employment_income_before_lsr", period)
    if is_supplied_input(person, "employment_income_before_lsr", period, pay):
        income = income - person("salary_sacrifice_broad_base_haircut", period)
    return income


def unique_parent_unit(person, period, unit_income):
    """Find the only other unit with a member at least 15 years older."""
    age = person("age", period)
    # Represent each unit once, even when two grandparents are the
    # oldest people in the home. Equal ages in different units also tie.
    eldest = person.get_rank(person.benunit, -age) == 0
    first = eldest & (person.get_rank(person.household, -age, condition=eldest) == 0)
    cutoff = age + 15
    unique = (
        (person.household.max(first * age) >= cutoff)
        & (person.household.max((eldest & ~first) * age) < cutoff)
        & ~person.benunit.any(first)
    )
    claimant = person("is_claimant_or_partner", period)
    if not is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        youngest, other = inferred_parent_ages(person, period, claimant, age)
        unique &= person.household.max(where(first, youngest, 0)) >= cutoff
        unique &= person.household.max(first * other) < cutoff
    return unique, person.household.sum(first * unit_income)


def sponsor_assessment(person, period, parameters):
    """Original sponsor and unit proxy, also used for the grant fallback."""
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
        & np.logical_not(is_renting)
    )
    previous = where(
        dependent_student_proxy, sponsor_income + benunit_income, benunit_income
    )
    return previous, dependent_student_proxy, benunit_income


class maintenance_loan_household_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan assessed household income"
    documentation = (
        "Student Finance England-style household income for maintenance loan assessment. "
        "This can be set explicitly in simulations. By default, the model estimates income. "
        "An at-home entry for a dependent student in a separate unit can identify "
        "a sponsor even in rented homes or with older parents. This requires exactly one other "
        "unit with an adult at least 15 years older. For that route and newly "
        "identified children in their parents' unit, count claimant and partner "
        "income before general loss relief. Deduct parents' pension payments "
        "that get tax relief from each parent's own income down to zero, then "
        "add the student's income after their own qualifying pension payments, "
        "floored at zero. Enter reference-year pay. "
        "Deduct £1,130 per other dependent child, counting HBAI dependants and "
        "under-20s in non-advanced education. Older children without income of "
        "their own and other students in the home count too. Where residence is "
        "entered or the student is in a separate unit, they count only as far as "
        "the result stays between the previous estimate and the one without them. "
        "A dependent child in the student's "
        "own unit rules out the separate-unit route. Enter is_claimant_or_partner "
        "for everyone if ages leave parent roles unclear. Supply assessed income "
        "if a sibling's support or family ties differ. Enter maintenance_loan_self_supported for "
        "three years of self-support before the course. "
        "A student pension deduction also triggers reassessment of an "
        "identifiable sponsor before general loss relief. Otherwise the "
        "existing sponsor and benefit-unit income estimates apply. "
        "A student is dependent only if none of the independence tests the model can see applies "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)): aged under 25 on the first "
        "day of the academic year (para 2(1)(a)), not in a couple (a proxy for para 2(1)(b)), and "
        "not a parent (a proxy for para 2(1)(j))."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.maintenance_loans
        in_higher_education = person("maintenance_loan_in_higher_education", period)
        under_independent_age = person("age", period) < p.independent_student_age
        is_parent = person("is_parent", period)
        is_couple = person.benunit("is_couple", period)
        previous, dependent_student_proxy, benunit_income = sponsor_assessment(
            person, period, parameters
        )
        candidate = (
            in_higher_education
            & under_independent_age
            & ~is_parent
            & ~dependent_student_proxy
            & can_use_parent_evidence(person, period)
        )
        entered = supplied_input(person, "maintenance_loan_living_arrangement", period)
        claimant = person("is_claimant_or_partner", period)
        net = person("net_income", period)
        age = person("age", period)
        # Paragraph 3(3) has no age limit: a son or daughter without income of
        # their own counts as mainly dependent on the parents.
        # They may support themselves: see `assessed` below.
        child = ~claimant & (
            person("is_hbai_dependent_child", period)
            | ((age < 20) & person("is_in_non_advanced_education", period))
        )
        parent_age = person.benunit.min(where(claimant, age, np.inf))
        other_child = ~claimant & ~child & (parent_age >= age + 15) & (net == 0)
        # Schedule 4 paras 3(2)-(3) and 5(2)(a). The student does not
        # attract the deduction even if recorded as a dependent child.
        allowance = p.household_income.dependent_child_deduction
        parental_income = max_(
            0,
            parental_taxable_income(person, period, net)
            - person("pension_contributions_relief", period),
        )
        unit_income = person.benunit.sum(claimant * parental_income - child * allowance)
        same_unit = in_parents_unit(person, period)
        self_supported = person("maintenance_loan_self_supported", period)
        # Another student in a unit of their own is the parents' child too.
        student_sibling = (
            in_higher_education
            & under_independent_age
            & (person.benunit.nb_persons() == 1)
            & ~is_parent
            & ~self_supported
            & (net == 0)
        )
        siblings = person.household.sum(student_sibling) - student_sibling
        income = unit_income + child * allowance
        # Paragraph 4(1)(b). Net income is before pension relief, including
        # when rebuilt from adjusted net income. Never offset a parent's pay.
        student = in_higher_education & person(
            "maintenance_loan_in_england_system", period
        )
        # Before loss relief, as for the parents (paragraph 1(o)).
        own_total = max_(parental_taxable_income(person, period, net), 0)
        relief = where(
            student,
            min_(own_total, person("pension_contributions_relief", period)),
            0,
        )
        # On the older sponsor route, deducting the student's pension from
        # post-loss family income can make an existing understatement worse.
        # Reassess a uniquely identified sponsor before general loss relief.
        reassess = (
            dependent_student_proxy
            & (relief > 0)
            & can_use_parent_evidence(person, period)
        )
        unique, other_income = unique_parent_unit(person, period, unit_income)
        separate = claimant & ~is_couple & unique & ~person.benunit.any(child)
        if entered is not None:
            candidate &= entered == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS
            candidate &= same_unit | separate
        else:
            candidate &= same_unit
        siblings = siblings + person.household.sum(other_child) - other_child
        candidate &= separate | ~may_be_student_child(person, period)
        candidate |= reassess & separate
        income = where(separate, other_income, income)
        residual = own_total - relief
        # The old total can leave out parents or hold income that doesn't
        # count, so taking the pension off can add to its error. Only a student
        # of 25 or over alone in the home is sure to come nearer.
        alone = (
            ~under_independent_age
            & (person.household.nb_persons() == 1)
            & (own_total == net)
        )
        previous = previous - where(alone, relief, 0)
        parent_student = student_parent_in_family(person, period)
        # In a unit of their own, the home must be settled too: without an
        # entry the away rate can stand for a student at the parents' home.
        arrangement = person("maintenance_loan_living_arrangement", period)
        settled = (entered is not None) | (
            arrangement == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS
        )
        own_unit = person.benunit.max(age) < age + 15
        independent = student & (
            parent_student | (self_supported & (same_unit | (own_unit & settled)))
        )
        # Disregard the parents' unit, but keep a partner's income in the
        # student's own unit. A dependent child of the student also qualifies.
        # Paragraph 4(1)(a) leaves out pay for work during the course.
        pay = person("taxable_employment_income", period)
        own_income = max_(own_total - pay - relief, 0)
        own = where(
            same_unit | parent_student, own_income, benunit_income - net + own_income
        )
        own = own - where(parent_student, allowance, 0)
        without = max_(0, income + residual)
        with_siblings = max_(0, income + residual - siblings * allowance)
        assessed = where(
            separate | (entered is not None),
            min_(max_(previous, with_siblings), without),
            with_siblings,
        )
        return select(
            [independent, candidate], [max_(0, own), assessed], default=previous
        )
