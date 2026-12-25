import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where


def secondary_class_1_threshold(person, period, class_1):
    """Annual earnings above which the secondary percentage applies.

    The secondary threshold (SSCBA 1992 s.9), raised to the upper secondary
    threshold for an earner under 21 (s.9A) and to the apprentice upper
    secondary threshold for a relevant apprentice under 25 (s.9B). s.9A(1A)
    gives s.9B priority, and s.9A still zero-rates an under-21 apprentice's
    earnings above the apprentice threshold up to the under-21 one, so the
    higher threshold applies. Earnings above it bear the secondary percentage
    (s.9A(9)-(10), s.9B(7)).

    `class_1` is a Class 1 parameter node, so a variable can apply the
    baseline and the reformed schedule with the same function.
    """
    thresholds = class_1.thresholds
    age_limits = class_1.secondary_zero_rate_age_limits
    age = person("age", period)
    under_21_threshold = where(
        age < age_limits.under_21_group,
        thresholds.upper_secondary_threshold,
        0,
    )
    relevant_apprentice = person("is_apprentice", period) & (
        age < age_limits.relevant_apprentice
    )
    apprentice_threshold = where(
        relevant_apprentice,
        thresholds.apprentice_upper_secondary_threshold,
        0,
    )
    weekly = max_(
        class_1.employer_scale.components[1].threshold,
        max_(under_21_threshold, apprentice_threshold),
    )
    # In the earnings' float32, so that where no zero rate applies the charge
    # is computed exactly as with the scalar secondary threshold.
    return np.asarray(weekly * WEEKS_IN_YEAR, dtype=np.float32)


def _secondary_rates(class_1):
    """The secondary percentage for employees and for full-year category A
    directors.

    In 2022-23 directors have the annual 14.53% (Health and Social Care Levy
    (Repeal) Act 2022 Sch. para 5(3)(b)). The secondary percentage did not
    change during any other year the model covers, so everyone shares it.
    """
    rate = class_1.employer_scale.components[1].rate
    directors = class_1.directors.full_year_category_a_2022_23
    return rate, directors.employer_rate if directors.in_effect else rate


def by_secondary_rate(person, period, amount, *class_1):
    """``amount`` at the secondary percentage for the category each person is
    in. It takes one rate for each Class 1 parameter node in ``class_1``.

    The whole amount is worked out at the ordinary rates and at the rates for
    directors, and only then selected. A reform's rate can be a 64-bit number,
    which changes the precision of all the arithmetic after it. So the ordinary
    rate can't move a director's amount, even in its last bit, and everyone else
    is charged exactly as with one rate for all.
    """
    rates = [_secondary_rates(node) for node in class_1]
    ordinary = amount(*(rate for rate, _ in rates))
    if not any(
        node.directors.full_year_category_a_2022_23.in_effect for node in class_1
    ):
        return ordinary
    return where(
        person("is_full_year_category_a_director", period),
        amount(*(float(director_rate) for _, director_rate in rates)),
        ordinary,
    )


def secondary_class_1_rate_changes(person, period, baseline_class_1, reform_class_1):
    """Whether the secondary percentage of the category each person is in
    differs between two Class 1 parameter nodes."""
    rate_b, director_rate_b = _secondary_rates(baseline_class_1)
    rate_r, director_rate_r = _secondary_rates(reform_class_1)
    changes = rate_b != rate_r
    director_changes = director_rate_b != director_rate_r
    if changes == director_changes:
        return changes
    return where(
        person("is_full_year_category_a_director", period), director_changes, changes
    )


def salary_sacrifice_cost_terms(person, period, current_law=False):
    """The salary sacrifice terms in an employer's cost and NIC earnings.

    Employment income includes salary sacrifice returned to ordinary pay and
    the broad-base haircut, so both are pay. Class 1 earnings also include the
    sacrifice above the cap (salary_sacrifice_pension_ni_excess), which bears
    employer NI but is neither cash pay nor an actual pension payment.

    With `current_law`, each term is its value under current law, so a
    variable can take each schedule's own terms. Returns the pay terms and
    the NIC-only earnings.
    """
    read = person.current_law if current_law else person
    pay = read("salary_sacrifice_returned_to_income", period) + read(
        "salary_sacrifice_broad_base_haircut", period
    )
    return pay, read("salary_sacrifice_pension_ni_excess", period)
