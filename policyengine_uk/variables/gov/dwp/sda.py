from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import amounts_above_nil

# Amounts are stored as 32-bit numbers, so a balance of exactly nil can come
# out as a small part of a penny, which rules that ask whether the allowance
# is paid would count.
HALF_PENNY = 0.005


def weekly_ceilings(p):
    """Upper estimates for undated payments, independent of the SDA award."""
    rates = p.sda.weekly_rates
    adult = p.JSA.contrib.amount_over_25
    return {
        "war_widows_pension": rates.war_widows_pension,
        "incapacity_benefit": rates.incapacity_benefit,
        "esa_contrib": adult + rates.esa_support_component,
        "jsa_contrib": adult,
        "maternity_allowance": p.tax_credits.means_test.statutory_parental_pay.weekly_rate,
        "overlapping_widowed_parents_allowance": rates.widowed_parents_allowance,
    }


def sda_overlap(person, period, parameters):
    """What the overlapping benefits take off the full award in the year.

    The rules work week by week: in each week that another benefit is paid for,
    it takes off its own amount, up to that week's allowance. With the number
    of those weeks entered, the deduction is the benefits' total, up to the
    allowance for those weeks. This takes the benefits as paid in the same
    weeks at one rate.

    Without it, the benefits are taken as paid all year, which can deduct too
    much from someone who had them for part of it. Limits keep the result at
    least as near to the weekly rules as the full award is, for a benefit paid
    at one rate: the deduction must be no more than twice the true one.

    - Maternity Allowance is payable for 39 weeks at most.
    - A benefit takes off no more than twice the allowance for each week that
      its amount must cover, which its highest weekly rate gives.
    - State Pension reached in the year is taken as the full new rate, paid
      from the day it was reached. That holds for rates up to twice the full
      one, so for a protected payment too.

    They can't hold where a report includes additional pension that isn't
    entered as such, or for a new State Pension reached in an earlier year and
    paid above the full rate for part of this one.
    """
    p = parameters(period).gov.dwp
    award = person("sda_pre_overlap", period)
    weekly = award / WEEKS_IN_YEAR
    amounts = amounts_above_nil(person, period, p.sda.overlapping_benefits)
    total = sum(amounts.values(), person.empty_array())

    limited = dict(amounts)
    for name, highest in weekly_ceilings(p).items():
        if name in limited and highest > 0:
            limited[name] = limited[name] * min_(1, 2 * weekly / highest)
    if "maternity_allowance" in limited:
        limited["maternity_allowance"] = min_(
            limited["maternity_allowance"], p.sda.maternity_allowance_weeks * weekly
        )
    full_pension = p.state_pension.new_state_pension.amount
    if "overlapping_state_pension" in limited and full_pension > 0:
        pension_type = person("state_pension_type", period)
        old = pension_type == pension_type.possible_values.BASIC
        months = person("months_since_state_pension_age", period)
        covered = where(months < MONTHS_IN_YEAR, 1, 2) * weekly / full_pension
        basic = p.state_pension.basic_state_pension.amount
        basic_share = min_(1, 2 * weekly / basic) if basic > 0 else 1
        limited["overlapping_state_pension"] = limited[
            "overlapping_state_pension"
        ] * where(old, basic_share, min_(1, covered))
    most = person.empty_array()
    for amount in limited.values():
        most = max_(most, amount)

    weeks = person("sda_overlapping_benefit_weeks", period)
    return where(
        weeks > 0,
        min_(total, min_(weeks, WEEKS_IN_YEAR) * weekly),
        min_(most, award),
    )


def sda_after_overlap(person, period, parameters):
    """The full award less the overlapping benefits, never below nil."""
    balance = person("sda_pre_overlap", period) - sda_overlap(
        person, period, parameters
    )
    return where(balance < HALF_PENNY, 0, balance)


class sda(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance"
    documentation = (
        "Severe Disablement Allowance payable after the overlapping benefits "
        "rules. Regulation 4(5)(a) of the Social Security (Overlapping "
        "Benefits) Regulations 1979 deducts a contributory benefit from a "
        "non-contributory one, regulation 6 and Schedule 1 deduct a war "
        "widow's or widower's pension, and regulation 12 deducts the whole of the "
        "other benefit except additional pension and graduated retirement "
        "benefit. Only the balance is payable. The rules compare benefits "
        "for the same weeks. Enter `sda_overlapping_benefit_weeks` for "
        "someone who had the other benefits for part of the year; without it "
        "they are taken as paid all year, within limits that keep a benefit "
        "paid at one rate at least as near to the weekly rules as the full "
        "award would be, if any additional pension is entered. Carer's Allowance is reduced "
        "by this allowance, not the other way round "
        "(gov.dwp.carers_allowance.overlapping_benefits)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/597/schedule/1",
    )

    def formula(person, period, parameters):
        return sda_after_overlap(person, period, parameters)
