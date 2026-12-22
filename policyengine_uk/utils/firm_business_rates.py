"""Business rates of a firm, worked out property by property.

Rates are charged on each property. A firm record holds one total rateable
value, so a firm with several properties is split into up to three groups: its
largest property, its second largest, and the rest, which are taken to be equal
in size. Arrays of shape (3, number of firms) hold one row per group.

A firm that does not give its largest value is one property worth the total: it
is in the first row, with a count of 1, and the other rows are 0.
"""

from dataclasses import dataclass

import numpy as np
from policyengine_core.model_api import ArrayLike, max_, min_, select, where

GROUPS = 3


@dataclass
class Characteristics:
    """What the rules need to know about each firm, besides its values."""

    england: ArrayLike
    london: ArrayLike
    city_of_london: ArrayLike
    wales: ArrayLike
    scotland: ArrayLike
    northern_ireland: ArrayLike
    district: ArrayLike
    occupied: ArrayLike
    charity: ArrayLike
    rhl: ArrayLike
    industrial: ArrayLike
    ni_industrial_derating: ArrayLike
    wales_retail: ArrayLike
    wales_higher_excluded: ArrayLike
    relief_class: ArrayLike
    scottish_island: ArrayLike
    tobacco_or_vape: ArrayLike
    wales_childcare: ArrayLike
    wales_post_office: ArrayLike
    n_properties: ArrayLike
    n_authorities: ArrayLike
    by_property: ArrayLike


@dataclass
class TransitionalBills:
    """Yearly bills by property group under the transitional schemes.

    ``gross`` is value times multiplier, ``supplement`` the Transitional Relief
    Supplement, ``cap_relief`` what the cap takes off before other reliefs
    (England, Scotland), ``small_business_relief`` the Supporting Small
    Business and Small Business Transitional reliefs, which come off after the
    small business reliefs, and ``wales_relief`` the Welsh reduction, which
    comes off last. Every field is float32, as firm variables are stored,
    whether or not the firm gives an earlier rateable value: an input that
    changes no rule then changes no bit of any result.
    """

    gross: ArrayLike
    supplement: ArrayLike
    cap_relief: ArrayLike
    small_business_relief: ArrayLike
    wales_relief: ArrayLike


def characteristics(firm, period) -> Characteristics:
    region = firm("firm_region", period)
    regions = region.possible_values
    n_properties = firm("firm_n_properties", period)
    return Characteristics(
        england=firm("firm_rates_in_england", period),
        london=region == regions.LONDON,
        city_of_london=firm("firm_in_city_of_london", period)
        & (region == regions.LONDON),
        wales=region == regions.WALES,
        scotland=region == regions.SCOTLAND,
        northern_ireland=firm("firm_rates_in_northern_ireland", period),
        district=firm("firm_northern_ireland_district", period),
        occupied=firm("firm_property_occupied", period),
        charity=firm("firm_is_charity", period),
        rhl=firm("firm_is_rhl_property", period),
        industrial=firm("firm_is_industrial_property", period),
        ni_industrial_derating=firm(
            "firm_northern_ireland_industrial_derating", period
        ),
        wales_retail=firm("firm_is_wales_retail_property", period),
        wales_higher_excluded=firm("firm_is_wales_higher_multiplier_excluded", period),
        relief_class=firm("firm_rates_relief_property_class", period),
        scottish_island=firm("firm_rates_on_scottish_island", period),
        tobacco_or_vape=firm("firm_is_tobacco_or_vape_shop", period),
        wales_childcare=firm("firm_is_wales_childcare_property", period),
        wales_post_office=firm("firm_is_wales_post_office", period),
        n_properties=n_properties,
        n_authorities=firm("firm_n_local_authorities", period),
        by_property=(n_properties > 1)
        & (firm("firm_largest_property_rateable_value", period) > 0),
    )


def property_values(firm, period, facts: Characteristics) -> ArrayLike:
    """Rateable value of one property in each group."""
    total = firm("firm_rateable_value", period)
    largest = firm("firm_largest_property_rateable_value", period)
    second = firm("firm_second_largest_property_rateable_value", period)

    exact_total = total.astype(np.float64)
    n = max_(facts.n_properties, 2).astype(np.float64)
    first = np.clip(largest.astype(np.float64), exact_total / n, exact_total)
    others = exact_total - first
    others_average = others / (n - 1)
    # With two properties the bounds meet at the remainder.
    second = np.clip(
        where(second > 0, second, others_average).astype(np.float64),
        others_average,
        where(n == 2, others, max_(min_(first, others), others_average)),
    )
    rest = where(n > 2, (others - second) / max_(n - 2, 1), 0)
    one_property = np.zeros_like(exact_total)
    return np.stack(
        [
            where(facts.by_property, first, exact_total),
            where(facts.by_property, second, one_property),
            where(facts.by_property, rest, one_property),
        ]
    ).astype(np.float32)


def property_counts(facts: Characteristics) -> ArrayLike:
    """Number of properties in each group."""
    ones = np.ones_like(facts.n_properties)
    return np.stack(
        [
            ones,
            where(facts.by_property, ones, 0),
            where(facts.by_property, facts.n_properties - 2, 0),
        ]
    )


def total_over_properties(facts: Characteristics, amounts: ArrayLike) -> ArrayLike:
    """Firm total of an amount given per property in each group."""
    return (property_counts(facts) * amounts).sum(axis=0)


def multiplier(rates, facts: Characteristics, value: ArrayLike) -> ArrayLike:
    """Multiplier (poundage in Scotland) of a property worth ``value``.

    ``rates`` is the gov.hmrc.business_rates parameter node of the year.
    """
    # England
    p = rates.multipliers
    # The RHL multipliers apply to occupied property only.
    is_rhl = facts.rhl & facts.occupied
    # Before 2024-25 unoccupied property and charities paid the standard
    # multiplier whatever their rateable value.
    small_allowed = p.small_business_applies_to_empty_and_charities | (
        facts.occupied & ~facts.charity
    )
    is_small = (value < p.small_business_threshold) & small_allowed
    is_high_value = value >= p.high_value_threshold
    small = where(is_rhl, p.small_business_rhl, p.small_business)
    standard = where(is_rhl, p.standard_rhl, p.standard)
    england = where(is_high_value, p.high_value, where(is_small, small, standard))
    # The City of London adds its premium to each national multiplier: the
    # small business premium to the small business multipliers, the
    # standard premium to the rest.
    city = rates.city_of_london_premium
    if city.modelled:
        premium = where(is_small & ~is_high_value, city.small_business, city.standard)
        england = england + where(facts.city_of_london, premium, 0)

    # Wales
    w = rates.wales.multipliers
    is_wales_retail = facts.wales_retail & (value < w.retail_threshold)
    is_wales_higher = (value > w.higher_threshold) & ~facts.wales_higher_excluded
    wales = select(
        [is_wales_retail, is_wales_higher],
        [w.retail, w.higher],
        default=w.standard,
    )

    # Scotland
    s = rates.scotland.poundage
    supplement = select(
        [value > s.higher_threshold, value > s.intermediate_threshold],
        [s.higher_supplement, s.intermediate_supplement],
        default=0,
    )
    scotland = s.basic + supplement

    # Northern Ireland: regional rate plus the council's district rate. A
    # firm with no district takes the simple mean of the councils' rates.
    ni = rates.northern_ireland
    if ni.modelled:
        unknown = facts.district.possible_values.UNKNOWN
        district_rate = where(
            facts.district == unknown,
            mean_district_rate(ni.district_rate, unknown.name),
            ni.district_rate[facts.district],
        )
        northern_ireland = ni.regional_rate + district_rate
    else:
        northern_ireland = 0

    return where(
        facts.wales,
        wales,
        where(
            facts.scotland,
            scotland,
            where(facts.northern_ireland, northern_ireland, england),
        ),
    )


def mean_district_rate(district_rates, unknown: str) -> float:
    """The simple mean of the Northern Ireland district councils' rates for
    the year, leaving out the placeholder for an unknown district. It is not
    weighted by net annual value, which the model does not hold by
    council."""
    councils = [name for name in district_rates if name != unknown]
    return sum(float(district_rates[name]) for name in councils) / len(councils)


def _divisor_taper_share(value, full_threshold, taper_end):
    """Share of the bill relieved where the chargeable amount is the bill
    divided by E, with E = band width / (rateable value - full threshold)
    rounded to three decimal places in the taper."""
    full_threshold = np.asarray(full_threshold, dtype=np.float64)
    taper_end = np.asarray(taper_end, dtype=np.float64)
    in_taper = (value > full_threshold) & (value <= taper_end)
    excess = where(in_taper, value - full_threshold, 1).astype(np.float64)
    e = np.round((taper_end - full_threshold) / excess, 3)
    return select([value <= full_threshold, in_taper], [1, 1 - 1 / e], default=0)


def england_small_business_share(
    rates, facts: Characteristics, values: ArrayLike, total: ArrayLike
) -> ArrayLike:
    """Small business rate relief in England, as a share of the bill.

    Only the main property gets it. Other properties are ignored if each is at
    or below one limit and all the firm's properties together are at or below
    another (SI 2023/1250 reg 2(4)).
    """
    p = rates.reliefs.small_business
    value = values[0]
    full_threshold = where(
        facts.rhl, p.rhl_full_relief_threshold, p.full_relief_threshold
    )
    taper_end = where(facts.rhl, p.rhl_taper_end_threshold, p.taper_end_threshold)
    # Sch 4ZA para 4(1): chargeable amount = gross / E. In the taper,
    # E = band width / (rateable value - full threshold), "calculated to
    # three decimal places only" (SI 2023/1250 reg 3(4)). The regulation
    # does not say round or truncate; this rounds to nearest.
    share = _divisor_taper_share(value, full_threshold, taper_end)
    aggregate_threshold = where(
        facts.london, p.london_aggregate_threshold, p.aggregate_threshold
    )
    others_ignored = (
        facts.by_property
        & (values[1] <= p.other_property_threshold)
        & (total <= aggregate_threshold)
    )
    eligible = (
        facts.england
        & facts.occupied
        & ~facts.charity
        & ((facts.n_properties == 1) | others_ignored)
    )
    shares = np.zeros((GROUPS, len(value)))
    shares[0] = where(eligible, share, 0)
    return shares


def _wales_relieved_properties(
    rates, facts: Characteristics, values: ArrayLike
) -> tuple[ArrayLike, ArrayLike]:
    """Share of the bill a relieved property gets, and how many get it.

    A firm that gives its largest value gets relief on its best two properties
    per local authority, ranked by the notional value the Order uses (WSI
    2017/1229 arts 11 and 12).
    """
    w = rates.wales.small_business
    # Chargeable amount = bill / E, E = 6,000 / (rateable value - 6,000)
    # calculated to three decimal places, rounding up or down (WSI 2017/1229
    # art 11(3)).
    share = _divisor_taper_share(values, w.full_relief_threshold, w.taper_end_threshold)
    # Property meeting the child care or post office conditions takes the E of
    # its own row of the art 11(2) table: 100% for child care up to £100,000;
    # 100% for a post office up to £9,000 and 50% up to £12,000. Where it also
    # meets the rateable value conditions the larger relief is taken. It does
    # not count towards the two-property limit (Business Wales guidance).
    childcare = facts.wales_childcare & (values <= w.childcare_rateable_value_limit)
    post_office_share = where(
        facts.wales_post_office,
        w.post_office_relief_rate.calc(values.flatten(), right=True).reshape(
            values.shape
        ),
        0,
    )
    special_share = max_(where(childcare, 1, 0), post_office_share)
    has_special_share = special_share > 0
    share = where(has_special_share, max_(share, special_share), share)
    share = where(facts.wales & facts.occupied & ~facts.charity, share, 0)
    counts = property_counts(facts)
    notional = values * share
    places = w.max_properties * max_(facts.n_authorities, 1)
    relieved = np.zeros_like(share)
    for group in range(GROUPS):
        ranked_before = np.zeros_like(places)
        for other in range(GROUPS):
            if other != group:
                before = (notional[other] > notional[group]) | (
                    (notional[other] == notional[group]) & (other < group)
                )
                ranked_before = ranked_before + where(before, counts[other], 0)
        relieved[group] = np.clip(places - ranked_before, 0, counts[group])
    relieved = where(
        facts.by_property, relieved, facts.n_properties <= w.max_properties
    )
    relieved = where(has_special_share, counts, relieved)
    return share, relieved


def wales_small_business_share(
    rates, facts: Characteristics, values: ArrayLike
) -> ArrayLike:
    """Small business rates relief in Wales, as a share of the bill.

    In a group of equal properties it is an average over those that get relief
    and those that do not.
    """
    share, relieved = _wales_relieved_properties(rates, facts, values)
    return share * (relieved / max_(property_counts(facts), 1))


def _scottish_excluded_shop(rates, facts: Characteristics) -> ArrayLike:
    """Tobacco or vape shop excluded from the Small Business Bonus Scheme and
    retail, hospitality and leisure relief (Scottish Budget 2027-28, announced,
    not yet law)."""
    return rates.scotland.tobacco_and_vape_shops_excluded & facts.tobacco_or_vape


def scotland_small_business_share(
    rates, facts: Characteristics, values: ArrayLike, total: ArrayLike
) -> ArrayLike:
    """Small Business Bonus Scheme relief in Scotland, as a share of the bill.

    For a firm with several properties that gives its largest value, the total
    decides between 100% and the lower rates (levying regulations, reg 4).
    """
    s = rates.scotland.small_business_bonus
    if s.taper_in_effect:
        upper_share = s.middle_relief_rate + (1 - s.middle_relief_rate) * np.clip(
            (s.middle_threshold - values)
            / (s.middle_threshold - s.full_relief_threshold),
            0,
            1,
        )
        lower_share = s.middle_relief_rate * np.clip(
            (s.taper_end_threshold - values)
            / (s.taper_end_threshold - s.middle_threshold),
            0,
            1,
        )
    else:
        # 2022-23: fixed rates with no taper (SSI 2022/48 reg 3).
        upper_share = where(values <= s.full_relief_threshold, 1, s.middle_relief_rate)
        lower_share = where(values <= s.taper_end_threshold, s.middle_relief_rate, 0)
    one_property = where(values <= s.middle_threshold, upper_share, lower_share)
    several = where(
        total <= s.cumulative_full_relief_threshold,
        1,
        where(total <= s.cumulative_threshold, lower_share, 0),
    )
    # Retail, hospitality and leisure property from 2027-28 (announced): 100%
    # up to one threshold, then the middle rate tapering to nothing. Its full
    # and middle thresholds are the same, so it has no upper taper.
    r = s.retail_hospitality_leisure
    rhl_lower_share = s.middle_relief_rate * np.clip(
        (r.taper_end_threshold - values)
        / (r.taper_end_threshold - r.full_relief_threshold),
        0,
        1,
    )
    rhl_one_property = where(values <= r.full_relief_threshold, 1, rhl_lower_share)
    rhl_several = where(
        total <= r.cumulative_full_relief_threshold,
        1,
        where(total <= s.cumulative_threshold, rhl_lower_share, 0),
    )
    property_class = facts.relief_class
    is_rhl = r.in_effect & (property_class != property_class.possible_values.NONE)
    one_property = where(is_rhl, rhl_one_property, one_property)
    several = where(is_rhl, rhl_several, several)
    share = where(
        facts.by_property, several, where(facts.n_properties == 1, one_property, 0)
    )
    eligible = facts.scotland & facts.occupied & ~_scottish_excluded_shop(rates, facts)
    return where(eligible, share, 0)


def scotland_small_business_or_charitable_relief(
    rates, facts: Characteristics, values: ArrayLike, bills: ArrayLike, total
) -> ArrayLike:
    """Scottish Bonus Scheme or charitable relief of one property in each group.

    The Bonus Scheme is reduced by charitable relief but not below nil, so a
    property gets the larger of the two (levying regulations reg 3(4)).
    """
    bonus = bills * scotland_small_business_share(rates, facts, values, total)
    charitable = where(
        facts.charity & facts.occupied, bills * rates.reliefs.charity.rate, 0
    )
    return max_(bonus, charitable)


def scotland_hospitality_relief(
    rates, facts: Characteristics, values: ArrayLike, bills: ArrayLike, net
) -> ArrayLike:
    """Scottish retail, hospitality and leisure relief of one property in each
    group, after the firm's cap.

    ``bills`` are the gross rates the relief is a share of: the bill before
    other reliefs, which is the transitional limit where the cap applies
    (SSI 2026/69 reg 4(7)). ``net`` is what is left after the Bonus Scheme or
    charitable relief. A firm above the cap has each property's relief cut in
    the same proportion.
    """
    p = rates.scotland.hospitality_relief
    property_class = facts.relief_class
    live_music_venue = property_class == property_class.possible_values.LIVE_MUSIC_VENUE
    above_limit_allowed = ~live_music_venue | (values <= p.live_music_venue_limit)
    mainland_rate = where(
        values <= p.rateable_value_limit,
        p.rate[property_class],
        where(above_limit_allowed, p.above_limit_rate[property_class], 0),
    )
    island_rate = p.island_rate[property_class]
    on_island = facts.scottish_island & (island_rate > 0)
    relief = where(on_island, island_rate * net, min_(mainland_rate * bills, net))
    eligible = facts.scotland & facts.occupied & ~_scottish_excluded_shop(rates, facts)
    relief = where(eligible, max_(relief, 0), 0)
    total = total_over_properties(facts, relief)
    return relief * where(total > p.cap, p.cap / max_(total, 1), 1)


def wales_small_business_or_charitable_relief(
    rates, facts: Characteristics, values: ArrayLike, bills: ArrayLike
) -> ArrayLike:
    """Welsh small business or charitable relief of one property in each group.

    Where both apply the charity calculation is used (Sch 4ZA para 9).
    """
    charitable = where(facts.occupied, bills * rates.reliefs.charity.rate, 0)
    small_business = bills * wales_small_business_share(rates, facts, values)
    return where(facts.charity, charitable, small_business)


def scotland_mandatory_reliefs(firm, period, parameters) -> ArrayLike:
    """Small Business Bonus Scheme or charitable relief of one property in each
    group on Scottish rules (scotland_small_business_or_charitable_relief)."""
    rates = parameters(period).gov.hmrc.business_rates
    facts = characteristics(firm, period)
    return scotland_small_business_or_charitable_relief(
        rates,
        facts,
        property_values(firm, period, facts),
        bills_before_other_reliefs(firm, period, parameters),
        firm("firm_rateable_value", period),
    )


def scotland_hospitality_reliefs(firm, period, parameters) -> ArrayLike:
    """Scottish retail, hospitality and leisure relief of one property in each
    group (scotland_hospitality_relief), after the Bonus Scheme or charitable
    relief."""
    rates = parameters(period).gov.hmrc.business_rates
    facts = characteristics(firm, period)
    bills = bills_before_other_reliefs(firm, period, parameters)
    earlier_reliefs = scotland_mandatory_reliefs(firm, period, parameters)
    return scotland_hospitality_relief(
        rates,
        facts,
        property_values(firm, period, facts),
        bills,
        max_(bills - earlier_reliefs, 0),
    )


def scotland_base_year_multiplier(base_year, value: ArrayLike) -> ArrayLike:
    """Scottish poundage in 2022-23, the base year of the 2023 scheme."""
    return base_year.basic + select(
        [value > base_year.higher_threshold, value > base_year.intermediate_threshold],
        [base_year.higher_supplement, base_year.intermediate_supplement],
        default=0,
    )


def scotland_base_year_small_business_share(
    base_year, facts: Characteristics, values: ArrayLike, total: ArrayLike
) -> ArrayLike:
    """Small Business Bonus Scheme relief in 2022-23 (SSI 2022/48 reg 3)."""
    partial = (values <= base_year.bonus_property_threshold) & (
        total <= base_year.bonus_cumulative_threshold
    )
    share = where(
        total <= base_year.bonus_full_relief_threshold,
        1,
        where(partial, base_year.bonus_partial_relief_rate, 0),
    )
    eligible = (
        facts.scotland
        & facts.occupied
        & (facts.by_property | (facts.n_properties == 1))
    )
    return where(eligible, share, 0)


def _size_band(thresholds, values, amounts, small_threshold=None):
    """Pick the small, medium or large amount by rateable value."""
    small = thresholds.small if small_threshold is None else small_threshold
    return where(
        values <= small,
        amounts.small,
        where(values <= thresholds.large, amounts.medium, amounts.large),
    )


def _england_cap(scheme, facts, values):
    small_threshold = where(
        facts.london, scheme.threshold.small_london, scheme.threshold.small
    )
    return _size_band(scheme.threshold, values, scheme.cap, small_threshold)


@dataclass
class _SchemeYear:
    """Bills of one year, per property. ``ordinary`` is the bill before other
    reliefs without the cap, ``capped`` with it, ``net`` after the reliefs that
    come before the small business scheme, and ``final`` after that scheme."""

    ordinary: ArrayLike
    capped: ArrayLike
    net: ArrayLike
    final: ArrayLike
    in_small_business_scheme: ArrayLike


def england_2023_scheme(years, facts, values, total, base_values, base_total):
    """England's 2023 transitional and Supporting Small Business schemes.

    ``years`` are the business rates parameters from the year before the first
    to the last year wanted. ``values`` are on 1 April 2023 and ``base_values``
    on 31 March 2023.
    """
    before, *scheme_years = years
    base = base_values * before.multipliers.small_business
    base_share = england_small_business_share(before, facts, base_values, base_total)
    small_business_bill = base * (1 - base_share)
    in_small_business_scheme = base_share > 0
    bills = []
    previous = before
    for number, rates in enumerate(scheme_years):
        scheme = rates.transitional_relief.england_2023
        small = rates.multipliers.small_business
        inflation = (
            1
            if number == 0
            else np.round(
                small / previous.multipliers.small_business,
                int(scheme.fraction_decimal_places),
            )
        )
        own = multiplier(rates, facts, values)
        notional = values * small
        cap = base * (1 + _england_cap(scheme, facts, values)) * inflation
        ordinary = values * own
        # The part of the multiplier above the small business one is paid in
        # full (reg 12(3), U).
        capped = where(
            (notional > base) & (notional > cap), cap + values * (own - small), ordinary
        )
        net = capped * (1 - england_small_business_share(rates, facts, values, total))
        # The bill after small business relief rises by at most a cash amount a
        # year. Property that leaves the scheme cannot return (guidance paras
        # 24(c), 27 and 29).
        small_business_bill = small_business_bill + scheme.small_business_cash_cap
        in_small_business_scheme = in_small_business_scheme & (
            small_business_bill < net
        )
        final = where(in_small_business_scheme, small_business_bill, net)
        bills.append(
            _SchemeYear(ordinary, capped, net, final, in_small_business_scheme)
        )
        base = cap
        previous = rates
    return bills


def england_2026_scheme(
    years,
    facts,
    values,
    total,
    base_values,
    base_total,
    base_year_2023_scheme,
    rhl_cap_share,
):
    """England's 2026 transitional and Supporting Small Business schemes.

    ``base_year_2023_scheme`` is the 2025-26 outcome of the 2023 scheme, whose
    flag and bill count only for firms that gave a value for March 2023.
    """
    before, *scheme_years = years
    base = base_values * multiplier(before, facts, base_values)
    base_share = england_small_business_share(before, facts, base_values, base_total)

    # The small business scheme starts from the 2025-26 bill after the reliefs
    # it replaces, as if there had been no transitional relief (guidance paras
    # 32 to 39).
    from_2023_scheme = base_year_2023_scheme.in_small_business_scheme
    small_business_bill = where(
        from_2023_scheme, base_year_2023_scheme.final, base * (1 - base_share)
    )
    relief = before.reliefs.retail_hospitality_leisure
    is_rhl = facts.rhl & facts.occupied
    # The cash cap is per firm, so a firm above it had a lower effective rate
    # on every property (guidance para 34).
    eligible_bill = total_over_properties(facts, base_year_2023_scheme.final)
    rhl_rate = min_(
        relief.rate,
        relief.cap * np.clip(rhl_cap_share, 0, 1) / max_(eligible_bill, 1),
    )
    had_rhl_relief = is_rhl & (rhl_rate > 0)
    small_business_bill = small_business_bill * (1 - where(had_rhl_relief, rhl_rate, 0))
    in_small_business_scheme = (
        facts.occupied
        & ~facts.charity
        & ((base_share > 0) | from_2023_scheme | had_rhl_relief)
    )

    capping = np.ones_like(base, dtype=bool)
    notional = None
    bills = []
    previous = before
    for number, rates in enumerate(scheme_years):
        scheme = rates.transitional_relief.england_2026
        own = multiplier(rates, facts, values) + scheme.supplement
        ordinary = values * own
        cap_rate = _england_cap(scheme, facts, values)
        rhl_capped = is_rhl & np.isfinite(scheme.rhl_cap)
        cap_rate = where(is_rhl, min_(cap_rate, scheme.rhl_cap), cap_rate)
        if number == 0:
            notional = ordinary
            inflation = 1
        else:
            places = int(scheme.fraction_decimal_places)
            small = rates.multipliers.small_business
            previous_small = previous.multipliers.small_business
            # Each year's multiplier has its own year's supplement (reg 7(2)).
            previous_supplement = previous.transitional_relief.england_2026.supplement
            notional = notional * np.round(
                (small + scheme.supplement) / (previous_small + previous_supplement),
                places,
            )
            inflation = np.round(small / previous_small, places)
        cap = base * (1 + cap_rate) * inflation
        # Once the capped bill passes the ordinary one the cap ends for good
        # (reg 11(5) and (6)), read as the ordinary bill with the supplement.
        capping = capping & (notional > base) & (notional > cap) & (cap <= ordinary)
        capped = where(capping, cap, ordinary)
        net = capped * (1 - england_small_business_share(rates, facts, values, total))
        percentage_limit = small_business_bill * (1 + cap_rate) * inflation
        small_business_bill = where(
            rhl_capped,
            percentage_limit,
            max_(
                percentage_limit, small_business_bill + scheme.small_business_cash_cap
            ),
        )
        in_small_business_scheme = (
            in_small_business_scheme
            & (small_business_bill < net)
            & (~from_2023_scheme | scheme.covers_2023_scheme)
        )
        final = where(in_small_business_scheme, small_business_bill, net)
        bills.append(
            _SchemeYear(ordinary, capped, net, final, in_small_business_scheme)
        )
        base = cap
        previous = rates
    return bills


def _scotland_relief_share(rates, facts, small_business_share):
    """The Bonus Scheme is reduced by charitable relief, not below nil."""
    return max_(
        small_business_share, where(facts.charity, rates.reliefs.charity.rate, 0)
    )


def _scotland_net_bill(rates, facts, values, capped, small_business_share):
    """Bill after every relief that comes before Small Business Transitional
    Relief, which limits the bill net of the other reliefs (circular 7/2026,
    Small Business Transitional Relief and its example 5)."""
    net = capped * (1 - _scotland_relief_share(rates, facts, small_business_share))
    return net - scotland_hospitality_relief(rates, facts, values, capped, net)


def scotland_2023_scheme(years, facts, values, total, base_values, base_total):
    """Scotland's 2023 transitional and Small Business Transitional reliefs."""
    _, *scheme_years = years
    bills = []
    for rates in scheme_years:
        scheme = rates.transitional_relief.scotland_2023
        base_year = scheme.base_year
        base = base_values * scotland_base_year_multiplier(base_year, base_values)
        base_share = scotland_base_year_small_business_share(
            base_year, facts, base_values, base_total
        )
        base_relief = _scotland_relief_share(rates, facts, base_share)
        charity_share = where(facts.charity, rates.reliefs.charity.rate, 0)

        ordinary = values * multiplier(rates, facts, values)
        limit = base * _size_band(scheme.threshold, values, scheme.limit)
        capped = min_(ordinary, limit)
        share = scotland_small_business_share(rates, facts, values, total)
        net = _scotland_net_bill(rates, facts, values, capped, share)
        small_business_limit = (
            base * (1 - base_relief) + scheme.small_business_cash_increase
        )
        in_small_business_scheme = (base_share > charity_share) & (
            net > small_business_limit
        )
        final = where(in_small_business_scheme, small_business_limit, net)
        bills.append(
            _SchemeYear(ordinary, capped, net, final, in_small_business_scheme)
        )
    return bills


def scotland_2026_scheme(
    years, facts, values, total, base_values, base_total, base_year_2023_scheme
):
    """Scotland's 2026 transitional and Small Business Transitional reliefs.

    Unlike England, the small business scheme starts from the 2025-26 bill
    after every relief, transitional relief included (SSI 2026/70 reg 14(5)).
    """
    before, *scheme_years = years
    base = base_values * multiplier(before, facts, base_values)
    base_share = scotland_small_business_share(before, facts, base_values, base_total)
    charity_share = where(facts.charity, before.reliefs.charity.rate, 0)
    # Property that had the mainland hospitality relief in 2025-26 (SSI
    # 2025/40 reg 4) also qualifies (SSI 2026/70 reg 14(1)(a)), even where
    # the cap leaves it no relief (circular 7/2026, SBTR examples 6 and 7).
    # The islands relief (SSI 2024/55) is not an entry route.
    hospitality = before.scotland.hospitality_relief
    on_island = facts.scottish_island & (
        hospitality.island_rate[facts.relief_class] > 0
    )
    had_hospitality_relief = (
        facts.scotland
        & facts.occupied
        & ~on_island
        & (hospitality.rate[facts.relief_class] > 0)
        & (base_values <= hospitality.rateable_value_limit)
    )
    eligible = (
        (base_share > charity_share)
        | base_year_2023_scheme.in_small_business_scheme
        | had_hospitality_relief
    )
    deemed_amount = base_year_2023_scheme.final
    bills = []
    for rates in scheme_years:
        scheme = rates.transitional_relief.scotland_2026
        ordinary = values * multiplier(rates, facts, values)
        limit = base * _size_band(scheme.threshold, values, scheme.limit)
        capped = min_(ordinary, limit)
        share = scotland_small_business_share(rates, facts, values, total)
        net = _scotland_net_bill(rates, facts, values, capped, share)
        small_business_limit = deemed_amount + scheme.small_business_increase_share * (
            net - deemed_amount
        )
        in_small_business_scheme = eligible & (net > small_business_limit)
        final = where(in_small_business_scheme, small_business_limit, net)
        bills.append(
            _SchemeYear(ordinary, capped, net, final, in_small_business_scheme)
        )
    return bills


def _wales_transitional_relief(facts, years_and_values, reduction):
    """Average reduction per property in each group.

    In a group of equal properties some may get small business relief and
    others not, and the £300 test is made on each. ``years_and_values`` lists
    the years whose bills matter. ``reduction`` takes their net bills, as
    functions of the charity relief rate, for properties with the same relief.
    The properties relieved in one year are taken to be the first ones relieved
    in another.
    """
    counts = max_(property_counts(facts), 1)
    reliefs = [
        _wales_relieved_properties(rates, facts, values)
        for rates, values in years_and_values
    ]
    relieved_numbers = [relieved for _, relieved in reliefs]
    edges = np.sort(np.stack([0 * counts, *relieved_numbers, counts]), axis=0)

    def net_bill(rates, values, share, is_relieved):
        gross = values * multiplier(rates, facts, values)

        def after(charity_rate):
            relief = where(
                facts.charity & facts.occupied, charity_rate, share * is_relieved
            )
            return gross * (1 - relief)

        return after

    average = 0
    for low, high in zip(edges[:-1], edges[1:]):
        bills = [
            net_bill(rates, values, share, relieved >= high)
            for (rates, values), (share, relieved) in zip(years_and_values, reliefs)
        ]
        average = average + reduction(*bills) * (high - low) / counts
    return average


def _wales_reduction(scheme, facts, increase, bill):
    reduction = where(
        facts.occupied & (increase > scheme.minimum_increase),
        increase * scheme.relief_share,
        0,
    )
    return min_(reduction, bill)


def wales_2023_relief(years, facts, values, base_values):
    """Welsh 2023 reduction: a share of the rise at 1 April 2023.

    Charity relief is left out of the rise (WSI 2022/1350 regs 4 and 6), but
    the reduction comes off the bill after it.
    """
    before, first, rates = years[0], years[1], years[-1]

    def reduction(before_bill, first_bill, bill):
        return _wales_reduction(
            rates.transitional_relief.wales_2023,
            facts,
            first_bill(0) - before_bill(0),
            bill(rates.reliefs.charity.rate),
        )

    return _wales_transitional_relief(
        facts, [(before, base_values), (first, values), (rates, values)], reduction
    )


def wales_2026_relief(years, facts, values, base_values):
    """Welsh 2026 reduction: a share of the rise in the bill after reliefs."""
    before, first, rates = years[0], years[1], years[-1]

    def reduction(before_bill, first_bill, bill):
        present = bill(rates.reliefs.charity.rate)
        # A lower bill after 1 April 2026 replaces that day's (reg 5(2)).
        notional = min_(first_bill(first.reliefs.charity.rate), present)
        return _wales_reduction(
            rates.transitional_relief.wales_2026,
            facts,
            notional - before_bill(before.reliefs.charity.rate),
            present,
        )

    return _wales_transitional_relief(
        facts, [(before, base_values), (first, values), (rates, values)], reduction
    )


def _without_scheme(gross, share):
    """The outcome of a year for firms that did not give an earlier value."""
    net = gross * (1 - share)
    return _SchemeYear(gross, gross, net, net, np.zeros_like(gross, dtype=bool))


def _choose(condition, if_true: _SchemeYear, if_false: _SchemeYear) -> _SchemeYear:
    return _SchemeYear(
        *(
            where(condition, getattr(if_true, name), getattr(if_false, name))
            for name in _SchemeYear.__dataclass_fields__
        )
    )


def transitional_bills(firm, period, parameters) -> TransitionalBills:
    """Bills and transitional reliefs of one property in each group."""

    def rates_in(year):
        shifted = period.offset(year - period.start.year, "year")
        return parameters(shifted).gov.hmrc.business_rates

    def years_of(name, last_year):
        """Parameters from the year before a scheme to ``last_year``, or None
        if the scheme does not run in ``last_year``."""
        scheme = rates_in(last_year).transitional_relief[name]
        first_year = int(scheme.first_year)
        if not scheme.in_effect or last_year < first_year:
            return None
        return [rates_in(year) for year in range(first_year - 1, last_year + 1)]

    year = period.start.year
    rates = rates_in(year)
    facts = characteristics(firm, period)
    values = property_values(firm, period, facts)
    gross = values * multiplier(rates, facts, values).astype(np.float32)
    nothing = np.zeros_like(gross)
    result = TransitionalBills(gross, nothing, nothing, nothing, nothing)

    total = firm("firm_rateable_value", period).astype(np.float64)
    march_2023 = firm("firm_rateable_value_march_2023", period).astype(np.float64)
    march_2026 = firm("firm_rateable_value_march_2026", period).astype(np.float64)
    given_2023 = (march_2023 > 0) & (total > 0)
    given_2026 = (march_2026 > 0) & (total > 0)
    if not (given_2023.any() or given_2026.any()):
        return result

    exact_values = values.astype(np.float64)

    def earlier_values(earlier_total):
        """Each property changed in the same proportion as the total."""
        scaled = np.round(exact_values * earlier_total / max_(total, 1), 2)
        one_property = np.zeros_like(scaled)
        one_property[0] = earlier_total
        return where(facts.by_property, scaled, one_property)

    values_2023 = earlier_values(march_2023)
    values_2026 = earlier_values(march_2026)

    def apply_caps(applies, outcome: _SchemeYear, supplement):
        result.supplement = where(applies, supplement, result.supplement)
        result.cap_relief = where(
            applies, outcome.ordinary - outcome.capped, result.cap_relief
        )
        result.small_business_relief = where(
            applies, outcome.net - outcome.final, result.small_business_relief
        )

    # England
    years = years_of("england_2023", year)
    if years:
        outcome = england_2023_scheme(
            years,
            facts,
            exact_values,
            total,
            values_2023,
            march_2023,
        )[-1]
        apply_caps(facts.england & given_2023, outcome, 0)
    years = years_of("england_2026", year)
    if years:
        before = years[0]
        base_year = _without_scheme(
            values_2026 * multiplier(before, facts, values_2026),
            england_small_business_share(before, facts, values_2026, march_2026),
        )
        years_2023 = years_of("england_2023", year - len(years) + 1)
        if years_2023:
            base_year = _choose(
                given_2023,
                england_2023_scheme(
                    years_2023,
                    facts,
                    values_2026,
                    march_2026,
                    values_2023,
                    march_2023,
                )[-1],
                base_year,
            )
        outcome = england_2026_scheme(
            years,
            facts,
            exact_values,
            total,
            values_2026,
            march_2026,
            base_year,
            firm("firm_retail_hospitality_leisure_cap_share", period),
        )[-1]
        apply_caps(
            facts.england & given_2026,
            outcome,
            exact_values * rates.transitional_relief.england_2026.supplement,
        )

    # Scotland
    years = years_of("scotland_2023", year)
    if years:
        outcome = scotland_2023_scheme(
            years,
            facts,
            exact_values,
            total,
            values_2023,
            march_2023,
        )[-1]
        apply_caps(facts.scotland & given_2023, outcome, 0)
    years = years_of("scotland_2026", year)
    if years:
        before = years[0]
        gross_2025 = values_2026 * multiplier(before, facts, values_2026)
        net_2025 = _scotland_net_bill(
            before,
            facts,
            values_2026,
            gross_2025,
            scotland_small_business_share(before, facts, values_2026, march_2026),
        )
        base_year = _SchemeYear(
            gross_2025,
            gross_2025,
            net_2025,
            net_2025,
            np.zeros_like(gross_2025, dtype=bool),
        )
        years_2023 = years_of("scotland_2023", year - len(years) + 1)
        if years_2023:
            base_year = _choose(
                given_2023,
                scotland_2023_scheme(
                    years_2023,
                    facts,
                    values_2026,
                    march_2026,
                    values_2023,
                    march_2023,
                )[-1],
                base_year,
            )
        outcome = scotland_2026_scheme(
            years, facts, exact_values, total, values_2026, march_2026, base_year
        )[-1]
        apply_caps(facts.scotland & given_2026, outcome, 0)

    # Wales
    years = years_of("wales_2023", year)
    if years:
        relief = wales_2023_relief(years, facts, exact_values, values_2023)
        result.wales_relief = where(
            facts.wales & given_2023, relief, result.wales_relief
        )
    years = years_of("wales_2026", year)
    if years:
        relief = wales_2026_relief(years, facts, exact_values, values_2026)
        result.wales_relief = where(
            facts.wales & given_2026, relief, result.wales_relief
        )
    # The schemes work in float64; give their results in float32, as the early
    # return above does, so that giving a March value where no scheme runs
    # changes no later sum.
    return TransitionalBills(
        *(
            np.asarray(getattr(result, name), dtype=np.float32)
            for name in TransitionalBills.__dataclass_fields__
        )
    )


def bills_before_other_reliefs(firm, period, parameters) -> ArrayLike:
    """Bill of one property in each group before reliefs other than the cap.

    For a firm treated as one property this is the firm's own total, so that
    results are the same to the last digit as without property detail.
    """
    bills = transitional_bills(firm, period, parameters)
    by_group = bills.gross + bills.supplement - bills.cap_relief
    by_property = characteristics(firm, period).by_property
    by_group[0] = where(
        by_property,
        by_group[0],
        firm("firm_business_rates_before_other_reliefs", period),
    )
    return by_group


def bills_after_small_business_reliefs(firm, period, parameters) -> ArrayLike:
    """Bill of one property in each group in England after small business rate
    relief and Supporting Small Business relief."""
    rates = parameters(period).gov.hmrc.business_rates
    facts = characteristics(firm, period)
    values = property_values(firm, period, facts)
    share = england_small_business_share(
        rates, facts, values, firm("firm_rateable_value", period)
    )
    bills = bills_before_other_reliefs(firm, period, parameters) * (1 - share)
    schemes = transitional_bills(firm, period, parameters)
    return max_(bills - schemes.small_business_relief, 0)


# Reliefs worked out on what is left of the bill after
# firm_business_rates_main_reliefs, in this order. Each is a share of the bill
# left after the reliefs before it. Where every relief is a share of the bill
# (no cash cap and no threshold moved by the relief), the reliefs commute, so
# the total is the same whichever is applied first; only the split between
# reliefs depends on the order. A full relief takes all that is left.
RESIDUAL_RELIEFS = (
    "firm_improvement_rates_relief",
    "firm_partly_occupied_rates_relief",
    "firm_small_business_rate_relief_grace_period",
    "firm_scotland_fresh_start_relief",
    "firm_scotland_new_build_rates_relief",
    "firm_heat_network_rates_relief",
    "firm_public_lavatories_rates_relief",
    "firm_rural_rate_relief",
    "firm_scotland_day_nursery_rates_relief",
    "firm_scotland_district_heating_rates_relief",
    "firm_ni_back_in_business_rates_relief",
    "firm_ni_hardship_rates_relief",
)


def bill_left_before(firm, period, name: str) -> ArrayLike:
    """The firm's bill after firm_business_rates_main_reliefs and the reliefs
    listed before ``name`` in RESIDUAL_RELIEFS, not below nil."""
    bill = (
        firm("firm_gross_business_rates", period)
        + firm("firm_transitional_relief_supplement", period)
        - firm("firm_business_rates_main_reliefs", period)
    )
    for earlier in RESIDUAL_RELIEFS[: RESIDUAL_RELIEFS.index(name)]:
        bill = bill - firm(earlier, period)
    return max_(bill, 0)


def months_share(months: ArrayLike) -> ArrayLike:
    """Share of the year in a number of months, between 0 and 1."""
    return np.clip(months, 0, 12) / 12


def england_main_property_small_business_share(
    rates, facts: Characteristics, values: ArrayLike
) -> ArrayLike:
    """Small business rate relief share of the largest property on its own,
    as if the firm had no other property."""
    p = rates.reliefs.small_business
    full_threshold = where(
        facts.rhl, p.rhl_full_relief_threshold, p.full_relief_threshold
    )
    taper_end = where(facts.rhl, p.rhl_taper_end_threshold, p.taper_end_threshold)
    return _divisor_taper_share(values[0], full_threshold, taper_end)
