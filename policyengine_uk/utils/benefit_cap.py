"""The annual limits of the benefit cap, whose benefits it counts, and the
share of the year a grace period lifts it.

Universal Credit and Housing Benefit apply the same four annual limits (UC
Regs 2013 reg. 80A(2); HB Regs 2006 reg. 75CA(2)), each scheme deciding for
itself who is a single claimant. Both place a claimant in Greater London by
the home they occupy (reg. 80A(3); reg. 75CA(3)).
"""

from policyengine_core.model_api import (
    MONTHS_IN_YEAR,
    WEEKS_IN_YEAR,
    clip,
    max_,
    min_,
    select,
    where,
)

from policyengine_uk.utils.benefit_unit import occupied_value
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


def benefit_cap_annual_limit(benunit, period, parameters, single_claimant_rate):
    """The applicable annual limit for the single-claimant or other rate."""
    household_region = benunit.members.household("region", period)
    region = benunit.value_from_first_person(household_region)
    in_london = region == household_region.possible_values.LONDON
    cap = parameters(period).gov.dwp.benefit_cap
    return select(
        [
            single_claimant_rate & in_london,
            single_claimant_rate & ~in_london,
            ~single_claimant_rate & in_london,
            ~single_claimant_rate & ~in_london,
        ],
        [
            cap.single.in_london,
            cap.single.outside_london,
            cap.non_single.in_london,
            cap.non_single.outside_london,
        ],
    )


def benefit_cap_couple(benunit, period):
    """The single person or couple whose welfare benefits the cap counts.

    Each scheme names its own couple. For a family on Universal Credit it is
    the claimants, the members of the couple whose income the award assesses
    (is_uc_assessed_claimant): a single claimant or joint claimants, and the
    other member of a couple where one member claims as a single person
    (UC Regs 2013 reg 78(2)). Otherwise it is Housing Benefit's claimant and
    partner (is_claimant_or_partner; HB Regs 2006 regs 2(1), 75A). Both caps
    count this couple's welfare benefits (benefit_cap_welfare_benefits, and
    uc_benefit_cap_welfare_benefits without Housing Benefit). Universal Credit
    alone caps a family receiving both awards (UC Regs 2013 reg 80(2A); HB
    Regs 2006 reg 75F(1)(g)), so the Universal Credit couple counts. The two
    couples match unless the inputs set is_uc_claimant.
    """
    person = benunit.members
    on_universal_credit = benunit("universal_credit_pre_benefit_cap", period) > 0
    return where(
        benunit.project(on_universal_credit),
        person("is_uc_assessed_claimant", period),
        person("is_claimant_or_partner", period),
    )


def benefit_cap_exempts_carers(benunit, period, parameters):
    """Whether carers are outside the benefit cap where the family lives.

    Great Britain's cap counted Carer's Allowance, and gave carers no
    exemption, until 7 November 2016 (HB Regs 2006 regs 75F and 75G and UC
    Regs 2013 regs 79(4) and 83 as first in force). Northern Ireland's cap
    exempted carers, and left Carer's Allowance out, from its start on 31 May
    2016 (SR 2006/405 regs 73F(1)(h) and 73G). Until 7 November 2016 that
    covered only a claimant or partner; the model covers a young person too.
    An unknown country follows Great Britain.
    """
    exempt_in_great_britain = parameters(
        period
    ).gov.dwp.benefit_cap_carer_exemption_in_great_britain
    country = benunit.household("country", period)
    in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
    return where(in_northern_ireland, True, exempt_in_great_britain)


def counted_guardians_allowance(benunit, period, parameters, couple):
    """The couple's Guardian's Allowance, where the cap counts it.

    Great Britain's two caps counted it, and gave no exemption for it, until
    7 November 2016 (HB Regs 2006 reg 75G and UC Regs 2013 reg 79(4) as first in
    force), and so did Northern Ireland's Housing Benefit cap from its start on
    31 May 2016 (SR 2006/405 reg 73G). Since then entitlement lifts the cap. The
    model works by the year. 2016-17, the year of the change, keeps the cap and
    leaves the allowance out of it: that is nearer to the law than counting it
    in all 52 weeks.
    """
    for year in (period, period.offset(1, "year")):
        if parameters(year).gov.dwp.benefit_cap.guardians_allowance_exempt:
            return benunit.empty_array()
    return benunit.sum(benunit.members("guardians_allowance", period) * couple)


def counted_carers_allowance(benunit, period, parameters, couple):
    """The couple's Carer's Allowance, where the cap counts it."""
    exempt = benefit_cap_exempts_carers(benunit, period, parameters)
    if exempt.all():
        return benunit.empty_array()
    paid = benunit.sum(benunit.members("carers_allowance", period) * couple)
    return where(exempt, 0, paid)


def guardian_share(benunit, period, parameters, *, uc):
    """Share exempt under UC reg 83(1)(k) or HB reg 75F(1)(i).

    Positive child-weeks proxy weeks of entitlement, capped at a year.
    Zero gives no duration information for a legal holder (cash can be
    nil). Without dates assume different holders' weeks overlap fully.
    """
    person = benunit.members
    entitled = person("is_entitled_to_guardians_allowance", period)
    if (
        not entitled.any()
        or not parameters(period).gov.dwp.benefit_cap.guardians_allowance_exempt
    ):
        return benunit.empty_array()
    if uc:
        eligible = person(
            "is_uc_assessed_claimant", period
        ) & ~other_member_of_single_claim(person, period)
    else:
        eligible = person("is_claimant_or_partner", period) | (
            person("is_child_or_young_person_for_housing_benefit", period)
            & person("is_qualifying_young_person_for_child_benefit", period)
        )
    weeks = person("guardians_allowance_full_rate_child_weeks", period)
    duration = where(weeks > 0, min_(weeks, WEEKS_IN_YEAR), WEEKS_IN_YEAR)
    weeks = benunit.max(where(entitled & eligible, duration, 0))
    return occupied_value(benunit, weeks) / WEEKS_IN_YEAR


def grace_period_share(benunit, period, variable, periods_in_year):
    """The share of the year a grace period lifts the cap, from ``variable``.

    ``variable`` counts the months or weeks of this year. The engine carries
    an input into later years that have none, and a grace period ends, so only
    a count supplied for this year is used.
    """
    count = benunit(variable, period)
    if not is_supplied_input(benunit, variable, period, count):
        return benunit.empty_array()
    return clip(count, 0, periods_in_year) / periods_in_year


def uc_grace_period_share(benunit, period, parameters):
    """The share of the year's assessment periods in a grace period (UC Regs
    2013 reg. 82(1)(b)), at most one grace period's length."""
    share = grace_period_share(
        benunit, period, "uc_benefit_cap_grace_period_months", MONTHS_IN_YEAR
    )
    if not share.any():
        return share
    longest = parameters(
        period
    ).gov.dwp.universal_credit.benefit_cap.grace_period_months
    return min_(share, longest / MONTHS_IN_YEAR)


def uc_cap_exempt_share(benunit, period, parameters):
    """Approximate assessment periods by weeks, assuming maximum overlap
    with grace. Whole-year exemptions already set the cap to infinity."""
    grace = uc_grace_period_share(benunit, period, parameters)
    guardian = guardian_share(benunit, period, parameters, uc=True)
    return max_(grace, where(guardian < 1, guardian, 0))
