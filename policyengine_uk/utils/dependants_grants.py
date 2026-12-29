"""Education (Student Support) Regulations 2011, regulation 47."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount


def grant_terms(person, period, parameters, *, learning=False):
    """Return the maximum, income disregard and eligibility limit.

    The calculation year stands for the academic year starting in it.
    Without an entered couple preserve the former assessment from 2019.
    """
    dfe = parameters(period).gov.dfe
    grant = "parents_learning_allowance" if learning else "adult_dependants_grant"
    p = getattr(dfe, grant)
    if period.start.year >= 2025:
        return p.maximum, p.reduction_threshold, p.income_limit
    entered = person.benunit("student_support_entered_couple", period)
    if period.start.year >= 2019:
        previous = getattr(parameters("2025-01-01").gov.dfe, grant)
        return (
            np.where(entered, p.maximum, previous.maximum),
            p.reduction_threshold,
            np.where(entered, p.income_limit, previous.income_limit),
        )

    # Reg 47(7), courses beginning on or after 1 August 2013.
    thresholds = dfe.dependants_grants_threshold
    family = person.benunit
    children = family("parents_learning_allowance_dependent_children", period)
    couple = entered | (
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
        # reaches the allowance. Childcare Grant itself is assessed separately.
        threshold = (
            threshold
            + person("adult_dependants_grant_eligible", period)
            * dfe.adult_dependants_grant.maximum
            + exact_amount(person("childcare_grant", period))
        )
    # An exhausted adult grant still absorbs its share before the allowance.
    limit = threshold + p.maximum - 0.01 if learning else np.inf
    return p.maximum, threshold, limit
