"""Northern Ireland new claims before Universal Credit (SR 2017/190 art 4)."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    valued_household_sources,
)
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_support_spells import income_periods
from policyengine_uk.utils.shared_calculations import shared_calculation
from policyengine_uk.utils.supplied_inputs import replaces_definition, supplied_input
from policyengine_uk.variables.gov.dwp.can_claim_tax_credits_before_uc import (
    new_working_age_claim_before_uc,
)


def new_means_tested_claim(benunit, period):
    """A contributory payment counts as income and can still need a top-up."""
    new = new_working_age_claim_before_uc(benunit, period)
    if not new.any():
        return new
    # A direct take-up override can coexist with a continuing award.
    for name in (
        "income_support_reported",
        "jsa_income_reported",
        "esa_income_reported",
    ):
        new = new & ~benunit.any(benunit.members(name, period) > 0)
    return new


def new_claim_capital(benunit, period, parameters, ordinary):
    """Use the financial report plus the family's share of countable property.

    As in Housing Benefit, attribute unassigned property by adult count.
    SR 2008/280 reg 113 values it net of sale expenses and secured debt.
    """
    financial = benunit("benunit_reported_capital", period)
    if not (financial >= 0).any():
        return ordinary
    use_total = (financial >= 0) & new_means_tested_claim(benunit, period)
    if not use_total.any():
        return ordinary
    rules = parameters(period).gov.dwp.housing_benefit.means_test.capital
    household = benunit.household
    group = household.reference_entity
    amounts = {
        source: exact_amount(group(source, period))
        for source in rules.property_sources
        if source in rules.sources
    }
    property_value = household.transform_and_bubble_up(
        valued_household_sources(group, period, rules, amounts)
    )
    adults = benunit.members("is_claimant_or_partner", period)
    total = household.transform_and_bubble_up(group.sum(adults))
    share = property_value * benunit.sum(adults) / np.maximum(1, total)
    capital = round_to_penny(exact_amount(financial) + share, rules.round_down)
    return np.where(use_total, capital, ordinary)


def esa_claims(unit, period, rules):
    """Who can claim income-related ESA, and the weekly earnings it ignores.

    ESA Regs reg 41: the claimant does no work beyond the exempt work of reg
    45. Reg 42: the partner works under 24 hours, unless a carer (reg 43).
    Sch 7 paras 5 to 7: the claimant's exempt earnings are ignored, and £20 of
    the partner's within what the claimant leaves of the exempt work limit.
    """
    person = unit.members
    adult = person("is_claimant_or_partner", period)
    candidates = (
        adult
        & person("uc_limited_capability_for_work", period)
        & ~person("is_SP_age", period)
    )
    if not candidates.any():
        return candidates, unit.empty_array()
    hours = person("esa_income_remunerative_work_hours", period)
    works_as_partner = (
        adult
        & ~person("is_carer_for_benefits", period)
        & (hours >= rules.income.remunerative_work.partner_hours)
    )
    other_works = unit.project(unit.sum(works_as_partner)) > works_as_partner
    claims = (
        candidates
        & ~person("esa_income_claimant_remunerative_work", period)
        & ~other_works
    )
    exempt = rules.exempt_work
    own = person("esa_exempt_work_earnings", period)
    limit = np.where(
        hours < exempt.hours_limit,
        person("esa_exempt_work_higher_earnings_limit", period),
        exempt.lower_earnings_limit,
    )
    couple = ~unit.project(unit("is_single", period))
    partner = np.clip(limit - own, 0, rules.income.income_disregard_couple) * couple
    return claims, unit.max(np.where(claims, own + partner, 0))


def jobseekers(unit, period, work):
    """NI 1995/2705 art 3(2). Unspecified status defaults to unemployed."""
    person = unit.members
    adult = person("is_claimant_or_partner", period)
    hours = person("jsa_remunerative_work_hours", period)
    status = person("employment_status", period)
    seeker = (
        adult
        & (person("age", period) >= 18)
        & ~person("is_in_full_time_education", period)
        & (status != status.possible_values.RETIRED)
        & (status != status.possible_values.OTHER_INACTIVE)
        & (hours < work.claimant_hours)
    )
    return unit.any(seeker) & ~unit.any(adult & (hours >= work.partner_hours))


def new_ni_award(benunit, period, parameters, benefit, reported):
    """Apply NI 1995/2705 art 5 and SR 2008/280
    regs 41 to 45, 67 and Schs 4, 7 and 8. Keep the reported-claim screens
    separate. A family that could claim Income Support or ESA gets the higher.
    """
    new = new_means_tested_claim(benunit, period)
    if not new.any():
        return reported
    # An entered award of another of these benefits stands alone.
    others = ["income_support"]
    if benefit == "esa_income":
        others.append("jsa_income")
    else:
        # The ESA formula doesn't read JSA, so its result can be read here.
        new = new & (benunit("esa_income", period) <= 0)
    for name in others:
        entered = supplied_input(benunit, name, period)
        if entered is not None:
            new = new & ~(entered > 0)
    if not new.any():
        return reported

    award = benunit("ni_legacy_award", period)
    amount = award if benefit == "esa_income" else -award
    return np.where(new, np.maximum(0, amount), reported)


def combined_award(benunit, period, parameters):
    """One assessment for the two mutually exclusive awards."""
    new = new_means_tested_claim(benunit, period)
    if not new.any():
        return benunit.empty_array()
    work = parameters(period).gov.dwp.JSA.remunerative_work
    seekers = jobseekers(benunit, period, work)
    # Reading calculated LCW here would recurse through the person's ESA.
    # Keep possible assessed awards for the full screen inside the copy.
    person = benunit.members
    illness = supplied_input(person, "uc_limited_capability_for_work", period)
    if illness is None:
        illness = person("is_disabled_for_benefits", period) | person(
            "esa_contrib_use_assessed_award", period
        )
        support = supplied_input(person, "uc_limited_capability_for_WRA", period)
        if support is not None:
            illness = illness | support
    adults = person("is_claimant_or_partner", period)
    new = new & (seekers | benunit.any(illness & adults))
    if not new.any():
        return benunit.empty_array()
    # The means test works out the household's income again, so only the
    # households with a new claim are assessed, in a branch holding only them.
    claiming = benunit.project(new)
    with household_subset(benunit.simulation, "new_ni_award", claiming) as homes:
        unit = homes.simulation.populations["benunit"]
        award = _assessed_award(
            unit,
            period,
            parameters,
            unit.any(homes.take(claiming)),
            unit.any(homes.take(benunit.project(seekers))),
        )
        return benunit.max(homes.expand(unit.project(award)))


def _assessed_award(benunit, period, parameters, new, seekers):
    """Positive for ESA, negative for JSA, zero for neither."""
    # IS eligibility reads both awards. LCWRA also reads the person's own
    # ESA. Decide priority with neither new award in payment.
    inputs = {"jsa_income": benunit.empty_array(), "esa_income": benunit.empty_array()}
    # With income-related ESA set to zero there is no family payment to
    # attribute. Avoid screening permitted work to select its payee. Import
    # locally because the payee calculation itself imports esa_income.
    from policyengine_uk.variables.gov.dwp.has_own_esa_award import has_own_esa_award

    person = benunit.members
    if not replaces_definition(person, has_own_esa_award, period):
        inputs["has_own_esa_award"] = (
            (person("esa_contrib", period) > 0)
            | person("has_assessed_esa_contrib_award", period)
            | (person("esa_income_reported", period) > 0)
        )
    with shared_calculation(benunit.simulation, period, inputs) as branch:
        unit = branch.populations["benunit"]
        return _amount(unit, period, parameters, new, seekers)


def _amount(unit, period, parameters, new, seekers):
    dwp = parameters(period).gov.dwp
    person = unit.members
    adult = person("is_claimant_or_partner", period)
    claims, ignored = esa_claims(unit, period, dwp.ESA)
    esa = unit.any(claims)
    income_support = unit("income_support", period)
    single = unit("is_single", period)
    result = unit.empty_array()
    for benefit in ("esa_income", "jsa_income"):
        if benefit == "esa_income":
            if not esa.any():
                continue
            rules = dwp.ESA.income
            eligible = new & esa
            support = unit.any(claims & person("uc_limited_capability_for_WRA", period))
            component = np.where(support, rules.ni_support, rules.ni_work)
            # The main-phase adult rate also applies to under-25s in the
            # work-related group after the component ends (Sch 4 para 1).
            young = unit("is_single_person", period) & (
                unit("youngest_claimant_or_partner_age", period) < 25
            )
            component += young * (rules.amount_over_25 - rules.amount_18_24)
            # Sch 4 has no disability premium. Its para 7(1)(a) gives the
            # enhanced premium with the support component.
            rates = dwp.disability_premia
            enhanced = np.where(single, rates.enhanced_single, rates.enhanced_couple)
            component += (
                support * (unit("enhanced_disability_premium", period) <= 0) * enhanced
            )
            component -= (
                unit("income_support_disability_premium", period) / WEEKS_IN_YEAR
            )
            disregard = ignored
        else:
            rules = dwp.JSA.income
            eligible = new & seekers & (income_support <= 0) & ~esa
            component = 0
            disregard = np.where(
                unit("is_lone_parent", period),
                rules.income_disregard_lone_parent,
                np.where(
                    single, rules.income_disregard_single, rules.income_disregard_couple
                ),
            )
        eligible = eligible & (
            unit(benefit + "_assessable_capital", period) <= rules.capital.limit
        )
        if not eligible.any():
            continue
        amount = (
            unit("income_support_applicable_amount", period) + component * WEEKS_IN_YEAR
        )
        net_earnings = unit("income_support_net_earnings", period)
        ignored_earnings = np.minimum(disregard * WEEKS_IN_YEAR, net_earnings)
        income = (
            unit("income_support_applicable_income", period)
            - unit("income_support_tariff_income", period)
            + unit(benefit + "_tariff_income", period)
            + unit("income_support_earnings_disregard", period)
            - ignored_earnings
        )
        # A loss can't be set against other earnings (ESA Regs reg 98(11)).
        income = np.maximum(income, net_earnings - ignored_earnings)
        # Social security income includes contributory JSA and reported or
        # calculated ESA. Only a direct ESA excess is missing. Neither
        # benefit ignores Working Tax Credit, only Child Tax Credit (JSA Regs
        # Sch 7 para 6B, ESA Regs Sch 8 para 7).
        contributory = person("esa_contrib", period) - person(
            "esa_contrib_reported_or_calculated", period
        )
        income = np.maximum(0, income) + unit.sum(np.maximum(0, contributory) * adult)
        income += unit("working_tax_credit", period)
        award = np.maximum(0, amount - income)
        # Apply the IS spell convention only to families receiving MA.
        # Keep the ESA/JSA tariff, earnings disregard and WTC throughout.
        maternity = unit.any(adult & (person("maternity_allowance", period) > 0))
        if (eligible & maternity).any():
            extra = income - unit("income_support_applicable_income", period)
            timed = unit.empty_array()
            for start, end, current in income_periods(unit, period, parameters):
                timed += (end - start) * np.maximum(0, amount - extra - current)
            award = np.where(maternity, timed, award)
        if benefit == "esa_income":
            eligible = eligible & (award > income_support)
        else:
            award = -award
        result = np.where(eligible, award, result)
    return result
