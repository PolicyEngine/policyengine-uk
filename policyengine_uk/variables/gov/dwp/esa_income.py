from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_award_periods import in_each_part_of_the_year


def income_related_esa_award(benunit, period, reported_award):
    """Apply the mixed-age limit where the couple's income can be assessed."""
    tariff_income = benunit("esa_income_tariff_income", period)
    eligible = benunit("esa_income_eligible", period)
    award = where(eligible, max_(0, reported_award - tariff_income), 0)
    person = benunit.members
    couple = person("is_claimant_or_partner", period)
    pensioner = person("is_SP_age", period)
    apply_limit = benunit.any(couple & pensioner) & (award > 0)
    if not apply_limit.any():
        return award
    # A supplied exemption can cover councillor duties under reg 40(2)(a).
    # The input does not separate those earnings (Sch 7 para 7) from
    # permitted work (para 5).
    work = "esa_income_claimant_remunerative_work"
    works = person(work, period)
    if is_supplied_input(person, work, period, works):
        paid = person("esa_exempt_work_earnings", period) > 0
        apply_limit &= ~benunit.any(couple & ~pensioner & ~works & paid)
    if not apply_limit.any():
        return award
    limited = min_(award, benunit("esa_income_mixed_age_limit", period))
    limited = limited_in_each_part_of_the_year(
        benunit, period, apply_limit, award, limited
    )
    return where(apply_limit, limited, award)


def limited_in_each_part_of_the_year(benunit, period, applies, award, limited):
    """``limited``, the year's award within the mixed-age limit, except beside a
    carer whose Universal Credit covers some months of 2021-22: it takes a severe
    disability premium off the limit in those months only."""
    from policyengine_uk.variables.gov.dwp.esa_income_eligible import (
        without_income_related_esa,
    )

    parameters = benunit.simulation.tax_benefit_system.parameters
    # Universal Credit's work capability test can read this award.
    with without_income_related_esa(benunit, period, "esa_income_parts") as family:
        found = in_each_part_of_the_year(
            family, period, parameters, "esa_income_mixed_age_limit", lambda: applies
        )
    if found is None:
        return limited
    people, parts = found
    average = sum(length * min_(award, limit) for _, length, limit in parts)
    return where(benunit.any(people), average / MONTHS_IN_YEAR, limited)


def income_related_esa_award_on_reports(benunit, period, reported, members=None):
    """Screen open person reports, retaining each original claim's ownership.

    The claimant and partner share one claim. Other reporters have separate
    claims, each using the existing own-work and shared-capital/tariff proxy,
    and the model pays none once the reporter reaches pensionable age
    (Welfare Reform Act 2007 s.1(3)(c)).
    Selecting members changes only reports, never the original couple or
    the work/capital screen. This helper must not read payable-person status,
    which itself depends on the aggregate award.
    """
    person = benunit.members
    rules = benunit.simulation.tax_benefit_system.parameters(period).gov.dwp.ESA
    if members is not None:
        reported = reported * members
    couple = person("is_claimant_or_partner", period)
    couple_award = income_related_esa_award(
        benunit, period, benunit.sum(reported * couple)
    )
    works = person("esa_income_claimant_remunerative_work", period)
    pensionable_age = person("is_SP_age", period)
    capital = benunit("esa_income_assessable_capital", period)
    limit = rules.income.capital.limit
    within_capital = whole_pence(capital) <= whole_pence(limit)
    own_claim = ~couple & ~works & ~pensionable_age & benunit.project(within_capital)
    tariff = benunit.project(benunit("esa_income_tariff_income", period))
    own_awards = where(own_claim, max_(0, reported - tariff), 0)
    # The model pays each claim for the share of the year before its
    # abolition date (SI 2025/1148 art. 3A; SR 2025/176 art. 3A). The
    # claimant and partner share one claim, so one share.
    share = person("esa_income_payable_share", period)
    couple_share = benunit.max(where(couple, share, 0))
    return couple_award * couple_share + benunit.sum(own_awards * share)


class esa_income(Variable):
    value_type = float
    entity = BenUnit
    label = "ESA (income-based)"
    documentation = (
        "Reported income-related ESA screened through bounded pensionable "
        "age, Pension Credit, capital and remunerative work tests "
        "(esa_income_eligible). Where the claimant or partner has reached "
        "State Pension age, the couple's payment is also limited to their "
        "income shortfall (esa_income_mixed_age_limit) unless the paid claimant "
        "has a directly entered work exemption. Reports whose award "
        "has ended are left out (esa_income_report_closed): the owner's "
        "legacy benefits have closed, the owner is the claimant or "
        "partner of a family that claims Universal Credit, or the abolition "
        "of income-related ESA has ended the award. The model pays each claim "
        "for the share of the year before its abolition date "
        "(esa_income_payable_share). This is not a full entitlement model."
    )
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        person = benunit.members
        reported_award = person("esa_income_reported", period) * ~person(
            "esa_income_report_closed", period
        )
        return income_related_esa_award_on_reports(benunit, period, reported_award)
