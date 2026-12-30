"""Northern Ireland new claims before Universal Credit (SR 2017/190 art 4)."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.shared_calculations import shared_calculation
from policyengine_uk.variables.gov.dwp.can_claim_tax_credits_before_uc import (
    new_working_age_claim_before_uc,
)


def new_ni_award(benunit, period, parameters, benefit, reported):
    """Apply NI 1995/2705 art 5, SR 1996/198 regs 51, 83 and SR 2008/280
    regs 41, 67 and Sch 4. Keep the reported-claim screens separate.
    """
    new = new_working_age_claim_before_uc(benunit, period)
    if not new.any():
        return reported
    for name in (
        "income_support_reported",
        "jsa_income_reported",
        "esa_income_reported",
        "jsa_contrib_reported",
        "esa_contrib_reported",
    ):
        new = new & ~benunit.any(benunit.members(name, period) > 0)
    if not new.any():
        return reported

    dwp = parameters(period).gov.dwp
    # As in HB, a financial total cannot replace a share of property.
    capital = benunit("benunit_reported_capital", period)
    use_total = new & (capital >= 0)
    hb = dwp.housing_benefit.means_test.capital
    for source in hb.property_sources:
        if source in hb.sources:
            use_total = use_total & (benunit.household(source, period) <= 0)

    # IS eligibility reads both awards. LCWRA also reads the person's own
    # ESA. Decide priority with neither new award in payment. Only this
    # assessment uses the financial total in the two existing tariff tests.
    inputs = {"jsa_income": benunit.empty_array(), "esa_income": benunit.empty_array()}
    if use_total.any():
        for name in ("jsa_income_assessable_capital", "esa_income_assessable_capital"):
            inputs[name] = np.where(use_total, capital, benunit(name, period))
    with shared_calculation(benunit.simulation, period, inputs) as branch:
        unit = branch.populations["benunit"]
        person = unit.members
        adult = person("is_claimant_or_partner", period)
        available = new & (unit("income_support", period) <= 0)
        ill = (
            adult
            & person("uc_limited_capability_for_work", period)
            & (person("employment_income", period) <= 0)
            & (person("self_employment_income", period) <= 0)
        )
        esa = unit.any(ill)
        single = unit("is_single", period)
        if benefit == "esa_income":
            rules = dwp.ESA.income
            eligible = available & esa
            support = unit.any(ill & person("uc_limited_capability_for_WRA", period))
            component = np.where(support, rules.ni_support, rules.ni_work)
            # A component gives even a single under-25 the adult rate.
            young = unit("is_single_person", period) & (
                unit("youngest_claimant_or_partner_age", period) < 25
            )
            component += young * (rules.amount_over_25 - rules.amount_18_24)
            disregard = np.where(single, 0, rules.income_disregard_couple)
        else:
            rules = dwp.JSA.income
            work = dwp.JSA.remunerative_work
            hours = person("jsa_remunerative_work_hours", period)
            seeker = (
                adult
                & (person("age", period) >= 18)
                & ~person("is_in_full_time_education", period)
                & (hours < work.claimant_hours)
            )
            eligible = (
                available
                & ~esa
                & unit.any(seeker)
                & ~unit.any(adult & (hours >= work.partner_hours))
            )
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
            return reported
        amount = (
            unit("income_support_applicable_amount", period) + component * WEEKS_IN_YEAR
        )
        income = (
            unit("income_support_applicable_income", period)
            - unit("income_support_tariff_income", period)
            + unit(benefit + "_tariff_income", period)
            + unit("income_support_earnings_disregard", period)
            - np.minimum(
                disregard * WEEKS_IN_YEAR, unit("income_support_net_earnings", period)
            )
        )
        return np.where(
            eligible, np.maximum(0, amount - np.maximum(0, income)), reported
        )
