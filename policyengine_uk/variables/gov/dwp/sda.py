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


def benefit_weeks(person, period, name, p):
    """A separate duration can also come from the assessed JSA claim."""
    key = name.removeprefix("overlapping_")
    variable = f"sda_{key}_weeks"
    if variable not in person.simulation.tax_benefit_system.variables:
        return person.empty_array()
    weeks = person(variable, period)
    if name == "jsa_contrib":
        assessed = person("jsa_contrib_use_assessed_award", period)
        payable = person("jsa_contrib_assessed_payable_weeks", period)
        weeks = where(
            assessed & (weeks <= 0),
            min_(payable, p.JSA.contrib.maximum_payable_weeks),
            weeks,
        )
    return min_(max_(0, weeks), WEEKS_IN_YEAR)


def sda_overlap(person, period, parameters):
    """Compare each payment with SDA for its own weeks (regs 4 and 12).

    With only annual totals, take the largest limited deduction. Summing
    them could deduct SDA multiple times for the same short spell.
    """
    p = parameters(period).gov.dwp
    award = person("sda_pre_overlap", period)
    weekly = award / WEEKS_IN_YEAR
    amounts = amounts_above_nil(person, period, p.sda.overlapping_benefits)
    weeks = min_(person("sda_overlapping_benefit_weeks", period), WEEKS_IN_YEAR)

    ceilings = weekly_ceilings(p)
    limited = dict(amounts)
    for name, highest in ceilings.items():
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
        ceilings["overlapping_state_pension"] = where(old, basic, 2 * full_pension)
        basic_share = min_(1, 2 * weekly / basic) if basic > 0 else 1
        limited["overlapping_state_pension"] = limited[
            "overlapping_state_pension"
        ] * where(old, basic_share, min_(1, covered))
    # Two durations and their union determine the number of shared weeks.
    # Both benefits can use those weeks only up to one weekly SDA between them.
    union = where(weeks > 0, weeks, WEEKS_IN_YEAR)
    # Every covered week loses at least the smallest positive annual
    # payment divided by the union, capped at weekly SDA.
    floor = weekly
    for amount in amounts.values():
        floor = where(amount > 0, min_(floor, amount / union), floor)

    total = known = duration = rate_sum = most = lower = person.empty_array()
    count = sum((amount > 0).astype(int) for amount in amounts.values())
    dated = person.empty_array()
    for name, amount in amounts.items():
        own = min_(benefit_weeks(person, period, name, p), union)
        supplied = (own > 0) & (amount > 0)
        span = where(supplied, own, weeks)
        if name == "maternity_allowance":
            # A combined count can include weeks after maternity pay ends.
            span = where(
                (count > 1) & ~supplied,
                min_(span, p.sda.maternity_allowance_weeks),
                span,
            )
        deduction = min_(amount, weekly * span)
        total = total + deduction
        known = known + where(supplied, deduction, 0)
        duration = duration + where(supplied, own, 0)
        dated = dated + supplied
        rate_sum = rate_sum + np.divide(
            deduction, own, out=person.empty_array(), where=supplied
        )
        most = max_(most, where(supplied, 0, limited[name]))

        # At one rate, either this payment is deducted in full or it
        # consumes all SDA for at least amount / ceiling weeks. The
        # remaining weeks still lose at least the floor above.
        ceiling = ceilings.get(name, np.inf)
        shortest = where(
            supplied, own, min_(union, amount / where(ceiling > 0, ceiling, np.inf))
        )
        minimum = shortest * weekly + (union - shortest) * floor
        lower = max_(lower, min_(amount, minimum))

    shared = where((count == 2) & (dated == 2), max_(0, duration - union), 0)
    excess = shared * max_(0, rate_sum - weekly)
    deduction = where(weeks > 0, total, max_(known, most))
    # Twice a lower bound on the legal deduction is no further from
    # the weekly result than deducting nothing.
    incomplete = (weeks > 0) & (count > 1) & (dated < count)
    deduction = where(incomplete, min_(deduction, 2 * lower), deduction)
    return min_(union * weekly, deduction - excess)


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
        "the combined duration and sda_<benefit>_weeks for individual "
        "durations. Without dates the largest limited annual amount is "
        "used as an estimate. Carer's Allowance is reduced "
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
