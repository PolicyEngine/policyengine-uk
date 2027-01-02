"""Annual approximation to UC Reg 24(2) and NI Reg 25(2)."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.disability_awards import positive_award
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def component_shares(person, period, component, rates, higher_proxy=None):
    """Return paid and higher shares and whether the amount shows duration.

    Each assessment period has an addition or none, so a share is a whole
    number of twelfths, and at least one where anything was paid."""
    amount = person(component, period)
    name = component + "_category"
    category = person(name, period)
    c = category.possible_values
    known = category != c.NONE
    # PIP points can generate a category without anyone entering one.
    if (
        component in ("pip_dl", "pip_m")
        and known.any()
        and not is_supplied_input(person, name, period, category)
    ):
        known = False
    if component in ("pip_dl", "pip_m", "adp_daily_living", "adp_mobility"):
        top = category == c.ENHANCED
        top_weekly = rates.enhanced
        weekly = np.where(top, top_weekly, rates.standard)
    else:
        top = category == c.HIGHER
        top_weekly = rates.higher
        weekly = np.where(top, top_weekly, rates.lower)
        if component in ("dla_sc", "cdp_care"):
            weekly = np.where(category == c.MIDDLE, rates.middle, weekly)
    # Multiply whole pennies before dividing so an exact half rounds up.
    # A zero rate cannot show a shorter award from a positive payment.
    pence = exact_pence(amount)
    annual = exact_pence(weekly) * WEEKS_IN_YEAR
    duration = np.divide(
        12 * pence, annual, out=np.full_like(pence, 12), where=annual > 0
    )
    periods = np.clip(np.floor(duration + 0.5), 1, 12)
    paid = np.where(known & (amount > 0), periods / 12, amount > 0).astype(np.float32)
    measured = known & (amount > 0) & (weekly > 0)
    if higher_proxy is None:
        return paid, 0, measured
    # A zero cash rate leaves the top category as evidence of entitlement
    # but gives no way to estimate a shorter duration.
    higher = np.where(known, top * paid, higher_proxy)
    higher = np.where(top & (weekly == 0), 1, higher)
    # More than a year at the entered rate, and enough to show the top rate on
    # its own: the rate fell during the year. Split the months by the amount.
    # The margin keeps a full year at the entered rate out.
    gap = exact_pence(top_weekly) * WEEKS_IN_YEAR - annual
    fell = known & ~top & (duration > 12 * 1.001) & (gap > 0) & higher_proxy
    above = np.divide(
        12 * (pence - annual), gap, out=np.zeros_like(pence), where=gap > 0
    )
    months = np.clip(np.floor(above + 0.5), 0, 12)
    higher = np.where(fell, (months / 12).astype(np.float32), higher)
    return paid, higher, measured


def award_shares(person, period, parameters):
    """Add successive benefits, reserving higher periods before lower ones."""
    gov = parameters(period).gov
    dwp = gov.dwp
    child = dwp.universal_credit.elements.child
    tolerance = child.severely_disabled.benefit_amount_tolerance * WEEKS_IN_YEAR
    scotland = gov.social_security_scotland
    cdp = scotland.child_disability_payment
    adp = scotland.adult_disability_payment
    awards = {
        "dla": (
            "dla_sc",
            "dla_m",
            dwp.dla.self_care,
            dwp.dla.mobility,
            (person("dla_sc", period) > 0)
            & (
                person("dla_sc", period)
                >= dwp.dla.self_care.higher * WEEKS_IN_YEAR - tolerance
            ),
        ),
        "pip": (
            "pip_dl",
            "pip_m",
            dwp.pip.daily_living,
            dwp.pip.mobility,
            (person("pip_dl", period) > 0)
            & (
                person("pip_dl", period)
                >= dwp.pip.daily_living.enhanced * WEEKS_IN_YEAR - tolerance
            ),
        ),
    }
    if cdp.in_effect:
        awards["child_disability_payment"] = (
            "cdp_care",
            "cdp_mobility",
            cdp.care,
            cdp.mobility,
            person("has_highest_cdp_care_award", period),
        )
    if adp.in_effect:
        awards["adult_disability_payment"] = (
            "adp_daily_living",
            "adp_mobility",
            adp.daily_living,
            adp.mobility,
            person("has_enhanced_adp_daily_living_award", period),
        )

    lower = 0
    measured = False
    higher = person("is_blind", period)
    qualifying = child.disabled.qualifying_benefits
    for benefit, (care, mobility, rates, mobility_rates, proxy) in awards.items():
        care_share, high, care_measured = component_shares(
            person, period, care, rates, proxy
        )
        measured = measured | care_measured
        higher = higher + high
        if benefit in qualifying:
            mobile, _, mobile_measured = component_shares(
                person, period, mobility, mobility_rates
            )
            measured = measured | mobile_measured
            # Components can overlap. Only the longer duration is certain,
            # and its higher periods already count towards the higher tier.
            share = np.maximum(care_share, mobile)
            # A supplied total alone carries no information about duration.
            total_only = (person(care, period) <= 0) & (person(mobility, period) <= 0)
            paid = positive_award(person, period, benefit)
            lower = lower + paid * np.maximum(0, np.where(total_only, 1, share) - high)
    for benefit in qualifying:
        if benefit not in awards:
            lower = np.maximum(lower, positive_award(person, period, benefit))
    # The disability flag reports an award without specifying its length.
    fallback = person("is_disabled_for_benefits", period) & ~measured
    lower = np.maximum(lower, fallback)
    higher = np.minimum(higher, 1)
    return np.minimum(lower, 1 - higher), higher
