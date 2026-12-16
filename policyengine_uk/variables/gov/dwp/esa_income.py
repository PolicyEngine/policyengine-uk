from policyengine_uk.model_api import *


def income_related_esa_award(benunit, period, reported_award):
    """Screen the couple's report and limit it to the income shortfall where
    a claimant or partner has reached State Pension age."""
    tariff_income = benunit("esa_income_tariff_income", period)
    eligible = benunit("esa_income_eligible", period)
    award = where(eligible, max_(0, reported_award - tariff_income), 0)
    person = benunit.members
    pensioner = benunit.any(
        person("is_claimant_or_partner", period) & person("is_SP_age", period)
    )
    if not (pensioner & (award > 0)).any():
        return award
    limit = benunit("esa_income_mixed_age_limit", period)
    return where(pensioner, min_(award, limit), award)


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
    own_claim = ~couple & ~works & ~pensionable_age & benunit.project(capital <= limit)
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
        "income shortfall (esa_income_mixed_age_limit). Reports whose award "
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
