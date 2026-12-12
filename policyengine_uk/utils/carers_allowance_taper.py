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
from policyengine_core.commons.formulas import WEEKS_IN_YEAR, max_, min_, where

from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.couple_carer_award import limit_carer_benefit_to_one_partner
from policyengine_uk.utils.formula_origin import calculated_by
from policyengine_uk.utils.pence import stored_pence
from policyengine_uk.utils.supplied_inputs import supplied_input


def carers_allowance_weekly_by_part_of_year(person, period, parameters):
    """The weekly award, before the couple and overlap restrictions, in each
    part of the year, as (share of the year, weekly award, payment for the
    part) tuples. The weekly award is used for the couple's election before
    the payment cap or storage rounding. Only parts with a positive share
    are returned."""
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
    # For a limit in whole pence the excess is whole pence, which float32 holds
    # only to within half a step (1p as 0.0099999998); stored_pence reads them
    # back exactly, in float64, so the formula subtracts them from the rate in
    # float64.
    excess = (
        stored_pence(person("carers_allowance_weekly_earnings_above_limit", period))
        / 100
    )
    before_share = 1 - taper.applies
    before_weekly = eligible * where(gainfully_employed, 0, ca.rate)
    taper_share = taper.applies
    tapered_weekly = (
        eligible
        * np.isin(country, list(taper.countries))
        * max_(0, ca.rate - taper.rate * excess)
    )
    full_weekly = eligible * ca.rate
    full_award = taper_share * full_weekly.astype(np.float32) * WEEKS_IN_YEAR
    # Both routes pay the same stored full amount at zero reduction. Cap
    # the reduced payment at that amount for the part.
    tapered_award = where(
        tapered_weekly == ca.rate,
        full_award,
        min_(taper_share * tapered_weekly * WEEKS_IN_YEAR, full_award),
    )
    parts = (
        (before_share, before_weekly, before_share * before_weekly * WEEKS_IN_YEAR),
        (
            taper_share,
            where(gainfully_employed, tapered_weekly, full_weekly),
            where(gainfully_employed, tapered_award, full_award),
        ),
    )
    return [part for part in parts if part[0] > 0]


def carers_allowance_annual_award(parts):
    """The annual award the parts of the year add up to."""
    return sum(award for _, _, award in parts)


def carers_allowance_shares_of_year(person, period, parts):
    """From carers_allowance_weekly_by_part_of_year's parts: the share of the
    year in which the person has an award before the couple restriction, and
    the share in which the restriction leaves it with them. Where both
    partners have the same weekly award in a part, the restriction prefers the
    one with the larger award over the year, so a partner below the earnings
    limit keeps the award all year at any taper rate of zero or more."""
    # The capped amounts are for payment. A tie in one part is broken by
    # the annual value of the precise weekly awards.
    annual = None
    if len(parts) > 1:
        annual = sum(share * weekly * WEEKS_IN_YEAR for share, weekly, _ in parts)
    candidate = kept = 0
    for share, weekly, _ in parts:
        selected = limit_carer_benefit_to_one_partner(person, period, weekly, annual)
        candidate = candidate + share * (weekly > 0)
        kept = kept + share * (selected > 0)
    return candidate, kept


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


def carries_parts_of_year(person, period, model_variable, amount, parts_amount):
    """Whether amount, the annual value of model_variable (a stage before the
    payment), carries the parts of the year: the simulation calculates it with
    the model's own formula, and it matches what the parts give, so nothing
    else a reform changes, such as defined_for, has changed it."""
    return calculated_by_model(person, period, model_variable) & matches_parts_of_year(
        person, amount, parts_amount
    )
