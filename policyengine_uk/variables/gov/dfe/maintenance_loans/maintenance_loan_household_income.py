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


def mixed_generations(person, period, claimant, age):
    flagged = person("is_parent", period)
    mixed = person.benunit.any(claimant & flagged) & person.benunit.any(claimant & ~flagged)
    spread = person.benunit.max(claimant * age) + person.benunit.max(where(claimant, -age, -1000))
    return mixed & (spread >= 16)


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
        inside = person.benunit.any(first)
        unique &= -person.household.max(where(inside & claimant, -age, -1000)) >= cutoff
        unique &= person.household.max(where(inside & ~claimant, age, 0)) < cutoff
        unique &= ~person.household.any(inside & mixed_generations(person, period, claimant, age))
    return unique, person.household.sum(first * unit_income)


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
        "income before general loss relief less pension contributions, plus "
        "the student's own income. Enter parents' pay for the reference year. "
        "Deduct £1,130 per other dependent child, using HBAI dependency as a "
        "proxy. Supply assessed income if dependency or family ties differ. "
        "Otherwise the existing sponsor and benefit-unit income estimates apply. "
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
        benunit_income = person.benunit.sum(
            person.benunit.members("net_income", period)
        )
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
        child = (
            person("is_hbai_dependent_child", period)
            | (
                (person("age", period) < 20)
                & person("is_in_non_advanced_education", period)
            )
        ) & ~claimant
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
        income = unit_income + child * allowance
        if entered is not None:
            candidate &= entered == MaintenanceLoanLivingArrangement.LIVING_WITH_PARENTS
            unique, other_income = unique_parent_unit(person, period, unit_income)
            separate = claimant & ~is_couple & unique & ~person.benunit.any(child)
            income = where(separate, other_income, income)
            candidate &= same_unit | separate
        else:
            candidate &= same_unit
        return where(candidate, max_(0, income + net), previous)
