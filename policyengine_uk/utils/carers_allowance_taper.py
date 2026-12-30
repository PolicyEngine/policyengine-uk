"""Carer's Allowance before and under the Budget 2026 earnings taper.

Budget 2026 replaces the cliff edge at the earnings limit with a taper in
England and Wales from a date within 2030-31. Before the taper starts, a carer
above the limit gets nothing; once it applies, they get the rate less the
earnings above the limit. In the year it starts, each rule covers part of the
year. The couple restriction and the overlapping-benefit rule work week by
week, so each part gets them on its own award, weighted by its share of the
year.

A person's weekly award is the same in every part of the year in which it is
positive: the full rate wherever they are within the earnings limit, and the
tapered rate, which only the part under the taper pays, where their earnings
exceed it. So the annual amounts carry the parts as shares of the year: the
pre-overlap award is the candidate award scaled by the share the couple
restriction keeps, and the overlapping benefits come off for that share.

The shares describe an annual award only where the model's own formulas
calculate it from the parts of the year, and only where it is, for every
member of the benefit unit, the amount the parts give, positive exactly where
they give an award. An award that an input
supplies, or that a reform neutralizes or calculates with a formula of its
own, carries no dates even where it equals the model's: a value can't show
where it came from. And a reform that keeps the formula can still change the
amount, for example with defined_for. Either way the award gets the
whole-year treatment, and so does every stage after it.
"""

import numpy as np
from policyengine_core.commons.formulas import WEEKS_IN_YEAR

from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.overlapping_benefits import (
    award_after_overlap,
    award_share,
    in_northern_ireland,
    war_widows_pension_in,
)
from policyengine_uk.utils.formula_origin import calculated_by
from policyengine_uk.utils.supplied_inputs import supplied_input


def carers_allowance_weekly_by_part_of_year(person, period, parameters):
    """The weekly award, before the couple and overlap restrictions, in each
    part of the year, as (share of the year, weekly award) pairs. The list leaves
    out a part with no share of the year, so outside the year the taper
    starts in there is one part."""
    ca = parameters(period).gov.dwp.carers_allowance
    in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
    csp_replaces_ca = period.start.year >= 2025
    receives_ca = person("carers_allowance_reported", period) > 0
    meets_age_condition = person("age", period) >= ca.min_age
    # SSCBA 1992 s. 70(1): the hours count only for caring for a severely
    # disabled person (s. 70(2)), which the model takes to hold unless the
    # input says otherwise.
    meets_work_condition = (person("care_hours", period) >= ca.min_hours) & person(
        "cares_for_severely_disabled_person", period
    )
    would_claim = person("would_claim_carers_allowance", period)
    eligible = (
        ~(in_scotland & csp_replaces_ca)
        & (meets_work_condition | receives_ca)
        & would_claim
        & meets_age_condition
        & ~person("is_in_full_time_education_for_carers_allowance", period)
    )
    # SSCBA 1992 s. 70(1)(b): no allowance for anyone gainfully employed,
    # which reg. 8 of the 1976 Regulations defines by an earnings limit.
    # It applies to reported recipients too.
    gainfully_employed = person("is_gainfully_employed_for_carers_allowance", period)
    # Budget 2026 (para 6.13) replaces that cliff edge in England and Wales
    # with a taper: the weekly allowance less taper.rate for each pound of
    # weekly earnings above the limit.
    taper = ca.earnings_taper
    country = person.household("country", period).decode_to_str()
    excess = person("carers_allowance_weekly_earnings_above_limit", period)
    tapered = np.isin(country, list(taper.countries)) * np.maximum(
        0, ca.rate - taper.rate * excess
    )
    parts = (
        (1 - taper.applies, np.where(gainfully_employed, 0, ca.rate)),
        (taper.applies, np.where(gainfully_employed, tapered, ca.rate)),
    )
    return [(share, eligible * weekly) for share, weekly in parts if share > 0]


def carers_allowance_annual_award(parts):
    """The annual award the parts of the year add up to."""
    return sum(share * weekly * WEEKS_IN_YEAR for share, weekly in parts)


def allowance_after_overlap(person, period, parameters, award, candidate_variable=None):
    """Pay a candidate or the elected award without repeating the election.

    Only a modelled pre-overlap stage passes the candidate variable. An
    externally supplied award has no dates and need not have a candidate.
    """
    ca = parameters(period).gov.dwp.carers_allowance
    overlapping = np.maximum(person("carers_allowance_overlapping_benefits", period), 0)
    award_year = award_share(award, ca.rate)
    share_paid = 1
    if ca.earnings_taper.applies:
        # A reduced rate can represent a full year. Only the model's
        # own calculation tells us which weeks the taper covers.
        award_year = np.where(award_year == 1, 1, 0)
        if candidate_variable is not None and calculated_by_model(
            person, period, candidate_variable
        ):
            parts = carers_allowance_weekly_by_part_of_year(person, period, parameters)
            if len(parts) == 1:
                award_year = 1
            else:
                candidate = person("carers_allowance_pre_couple_limit", period)
                dated = matches_parts_of_year(
                    person, candidate, carers_allowance_annual_award(parts)
                ) & matches_parts_of_year(
                    person, award, np.where(award > 0, candidate, 0)
                )
                duration = sum(share * (weekly > 0) for share, weekly in parts)
                share_paid = np.where(dated, duration, 1)
                award_year = np.where(dated, duration, award_year)
    pension, share = war_widows_pension_in(
        person, period, overlapping, ca.overlapping_benefits
    )
    pension = np.where(in_northern_ireland(person, period), 0, pension)
    paid, _ = award_after_overlap(
        award, overlapping, pension, share, award_year, share_paid
    )
    return np.where(paid < HALF_PENNY, 0, paid)


def calculated_by_model(person, period, model_variable):
    """Whether the simulation calculates model_variable with the model's own
    formula: no input supplies it, and no reform neutralizes it or puts a
    formula of its own in place of the model's."""
    name = model_variable.__name__
    variable = person.simulation.tax_benefit_system.get_variable(name)
    return (
        supplied_input(person, name, period) is None
        and not variable.is_neutralized
        and calculated_by(person, name, period, model_variable)
    )


def matches_parts_of_year(person, amount, parts_amount):
    """Whether, for every member of the benefit unit, amount is parts_amount,
    what the parts of the year give: within half a penny, since annual
    amounts are float32, good to about a thousandth of a pound, and positive
    exactly where parts_amount is, since the couple restriction chooses only
    among partners whose award is positive."""
    same = (np.abs(amount - parts_amount) < HALF_PENNY) & (
        (amount > 0) == (parts_amount > 0)
    )
    return person.benunit.all(same)
