"""Education (Student Support) Regulations 2011, regulation 47."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    stored_supplied_value,
)


def assessed_component(person, period, name, sources=()):
    """Reg 42 and reg 47 use the prior financial year, two years back.

    Keep current family roles. Look for income records for each individual,
    ignoring calculated and carried amounts. A zero alone may be an API
    default, so require a dated age as evidence of a return for that person.
    """
    current = person(name, period)
    prior = period.last_year.last_year
    if prior.start.year < 2015:
        return current

    def entered(variable):
        value = stored_supplied_value(
            person.get_holder(variable), prior, person.simulation.branch_name
        )
        if value is not None and is_supplied_input(person, variable, prior, value):
            return value
        return None

    evidence = np.zeros(person.count, dtype=bool)
    found = False
    for source in (name, *sources):
        value = entered(source)
        if value is not None:
            evidence |= value != 0
            found = True
    if not found:
        return current
    age = entered("age")
    if age is not None:
        evidence |= age > 0
    if not evidence.any():
        return current
    return np.where(evidence, person(name, prior), current)


INCOME_SOURCES = (
    "employment_income",
    "self_employment_income",
    "private_pension_income",
    "savings_interest_income",
    "dividend_income",
    "miscellaneous_income",
    "property_income",
)


def after_childcare(person, period, contribution):
    """Reg 103(a)-(b). Subtract the amounts before any contribution."""
    return np.maximum(
        0,
        contribution
        - person("adult_dependants_grant_before_contribution", period)
        - person("childcare_grant_before_contribution", period),
    )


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
    children = family("parents_learning_allowance_dependent_children", period)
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
