from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._hb_money import (
    HBMoney,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_childcare_earnings_limit import (
    hb_covers_additional_disregard,
    hb_standard_earnings_disregard,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_accommodation_segments,
    hb_apply_defined_for,
    hb_uses_annual_override,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_wtc_disregard import (
    hb_segment_childcare_deduction,
    hb_segment_wtc_disregard,
)


def hb_capped_accommodation(benunit, period, accommodation):
    """Cap a full accommodation amount at the net earnings the standard
    disregard leaves."""
    net = max_(benunit("housing_benefit_net_earnings", period), 0)
    standard = hb_standard_earnings_disregard(benunit, period)
    return min_(max_(accommodation, 0), max_(net - standard, 0))


def hb_segment_earnings_disregard(benunit, period, parameters, accommodation):
    """Apply childcare and earnings limits to one full accommodation amount.
    Return the earnings disregard and childcare deduction. Use an annual
    override for the earnings disregard where present; otherwise apply its
    defined_for condition. Leave WTC to hb_segment_deductions so a condition
    on WTC can read the earnings disregard."""
    net = max_(benunit("housing_benefit_net_earnings", period), 0)
    standard = hb_standard_earnings_disregard(benunit, period)
    precise = isinstance(accommodation, HBMoney)
    if precise:
        net_money = HBMoney.from_amount(net)
        standard_money = HBMoney.from_amount(standard)
        capped = accommodation.nonnegative().minimum(
            (net_money - standard_money).nonnegative()
        )
        accommodation = capped.native
    else:
        accommodation = hb_capped_accommodation(benunit, period, accommodation)
    childcare = hb_segment_childcare_deduction(
        benunit, period, parameters, accommodation
    )
    name = "housing_benefit_applicable_income_disregard"
    if hb_uses_annual_override(
        benunit, period, name, housing_benefit_applicable_income_disregard.formula
    ):
        disregard = benunit(name, period)
        return (HBMoney.from_amount(disregard) if precise else disregard), childcare
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    additional_applies = benunit(
        "meets_housing_benefit_additional_earnings_disregard_conditions", period
    ) & hb_covers_additional_disregard(
        benunit, period, parameters, accommodation, childcare
    )
    passported = benunit("housing_benefit_on_passporting_benefit", period)
    if precise:
        additional = HBMoney.from_amount(p.worker).times_weeks(WEEKS_IN_YEAR)
        additional = additional.where(additional_applies, HBMoney.from_amount(0))
        disregard = net_money.where(passported, standard_money + capped + additional)
    else:
        additional = where(additional_applies, p.worker * WEEKS_IN_YEAR, 0)
        disregard = where(passported, net, standard + accommodation + additional)
    return hb_apply_defined_for(benunit, period, name, disregard), childcare


def hb_segment_deductions(benunit, period, parameters, accommodation):
    """Return the earnings disregard, WTC disregard and childcare deduction
    for one full accommodation amount. Use annual overrides where present;
    otherwise apply each variable's defined_for condition."""
    disregard, childcare = hb_segment_earnings_disregard(
        benunit, period, parameters, accommodation
    )
    precise = isinstance(accommodation, HBMoney)
    native_accommodation = accommodation.native if precise else accommodation
    wtc_disregard = hb_segment_wtc_disregard(
        benunit,
        period,
        parameters,
        hb_capped_accommodation(benunit, period, native_accommodation),
        childcare,
    )
    if precise:
        wtc_disregard = HBMoney.from_amount(wtc_disregard)
        childcare = HBMoney.from_amount(childcare)
    return disregard, wtc_disregard, childcare


class housing_benefit_applicable_income_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applicable income disregards"
    documentation = (
        "Sums disregarded from the claimant's and partner's net earnings. "
        "A lone parent has £25 a week, a couple £10 and anyone else £5, "
        "capped at net earnings. From 5 October 2026 the working-age "
        "Regulations add the specified or temporary accommodation disregard "
        "(housing_benefit_specified_or_temporary_accommodation_disregard), "
        "also capped at net earnings. The additional earnings disregard of "
        "£17.10 is added where a work condition is met and net earnings at "
        "least equal the other disregards (including that one), the childcare "
        "charges deducted and £17.10. A family on Universal Credit, Income "
        "Support, income-based Jobseeker's Allowance or income-related "
        "Employment and Support Allowance "
        "(housing_benefit_on_passporting_benefit) has all earnings "
        "disregarded, at any age: the working-age Regulations then apply "
        "(SI 2006/213 reg 5(1)(b)). The "
        "£20 standard disregard uses established qualifying routes or an "
        "explicit full-amount pre-assessment, without reconstructing partial "
        "carer/occupation earnings allocations. A pre-assessed permitted-work amount "
        "(housing_benefit_permitted_work_disregard) replaces the ordinary "
        "standard amount, retaining a higher lone-parent disregard. It does "
        "not replace the separate accommodation or additional disregard."
        " The annual result combines the capped deductions calculated with "
        "the full accommodation amount in each effective-date segment. "
        "Entitlement applies its income threshold and taper within those "
        "segments rather than using an averaged disregard as a weekly rule."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2026/978/regulation/2",
        "https://www.legislation.gov.uk/nisr/2026/157/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )

    def formula(benunit, period, parameters):
        return sum(
            hb_segment_earnings_disregard(benunit, period, parameters, accommodation)[0]
            * share
            for accommodation, share in hb_accommodation_segments(
                benunit, period, parameters
            )
        )
