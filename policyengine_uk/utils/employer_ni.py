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
    annual = np.asarray(weekly * WEEKS_IN_YEAR, dtype=np.float32)
    # NIC Act 2022 ss.1 and 6 allow alternative elections. Use the highest
    # available threshold. Both elected limits are already annual (s.8).
    veteran = person("claims_veteran_employer_ni_relief", period)
    site = person("claims_special_tax_site_employer_ni_relief", period)
    return max_(
        annual,
        max_(
            where(veteran, thresholds.veteran_upper_secondary_threshold, 0),
            where(site, thresholds.special_tax_site_upper_secondary_threshold, 0),
        ),
    ).astype(np.float32)


def baseline_employer_ni_change(person, period):
    """The baseline simulation's own pay response to employer NI, in pounds.

    Nil unless the baseline differs from its own baseline: it is itself a
    reform, or was given other inputs, such as a company car, after it was
    built.

    The formula that calls this reads its own variable on the baseline. Core
    finds a circle by looking for the same variable, period and branch name
    among the calculations under way in the simulation's tracer, whichever
    simulation they belong to. So a baseline that shares a tracer already in
    use works this out on a new one, and gets the shared one back. The shared
    trace then leaves out the calculations this makes on the baseline.
    """
    baseline = person.simulation.current_law_simulation()
    tracer = baseline.tracer
    if tracer.stack:
        baseline.tracer = type(tracer)()
    try:
        return np.asarray(
            person.current_law("employer_ni_fixed_employer_cost_change", period)
        )
    finally:
        baseline.tracer = tracer


def baseline_ni_response(response, pay):
    """The baseline's own pay response to employer NI, as it applies to `pay`.

    `response` is an amount in pounds, worked out at the baseline's pay. This
    simulation's `pay` before it can be lower, where the two are given
    different earnings or labour supply responds. So a fall takes no more than
    all of the pay, and a person with no pay has none to change.
    """
    return where(pay > 0, max_(response, -pay), 0)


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
