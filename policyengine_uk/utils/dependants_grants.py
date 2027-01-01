"""Education (Student Support) Regulations 2011, regulation 47."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import supplied_rows


def grant_terms(person, period, parameters, *, learning=False):
    """Return the maximum, income disregard and eligibility limit.

    The calculation year stands for the academic year starting in it.
    """
    dfe = parameters(period).gov.dfe
    grant = "parents_learning_allowance" if learning else "adult_dependants_grant"
    p = getattr(dfe, grant)
    if period.start.year >= 2019:
        return p.maximum, p.reduction_threshold, p.income_limit

    # Reg 47(7), courses beginning on or after 1 August 2013.
    thresholds = dfe.dependants_grants_threshold
    family = person.benunit
    # Reg 42(1)(e) and 47(7): a child who is a student is still a dependent
    # child here, although Parents' Learning Allowance leaves them out.
    name = "parents_learning_allowance_dependent_children"
    dependent = person("is_dependent_child_for_student_support", period)
    children = np.where(
        family.project(supplied_rows(family, name, period)),
        family(name, period),
        family.sum(dependent),
    )
    couple = family("student_support_entered_couple", period) | (
        family.sum(person("student_support_is_claimant_or_partner", period)) >= 2
    )
    threshold = np.select(
        [children == 0, (children == 1) & couple, (children > 1) & ~couple],
        [
            thresholds.no_child,
            thresholds.one_child,
            thresholds.lone_parent_multiple_children,
        ],
        default=thresholds.two_children_or_lone_parent,
    )
    if learning:
        # Reg 47(1): only the excess left after the first two elements
        # reaches the allowance. They take their basic amounts, and the income
        # limit that ends Childcare Grant today did not exist. Childcare Grant
        # itself is assessed separately.
        threshold = (
            threshold
            + person("adult_dependants_grant_eligible", period)
            * dfe.adult_dependants_grant.maximum
            + exact_amount(person("childcare_grant_basic_amount", period))
        )
    # An exhausted adult grant still absorbs its share before the allowance.
    limit = threshold + p.maximum - 0.01 if learning else np.inf
    return p.maximum, threshold, limit
