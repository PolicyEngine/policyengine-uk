from policyengine_uk.model_api import *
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
    accommodation = hb_capped_accommodation(benunit, period, accommodation)
    childcare = hb_segment_childcare_deduction(
        benunit, period, parameters, accommodation
    )
    name = "housing_benefit_applicable_income_disregard"
    if hb_uses_annual_override(
        benunit, period, name, housing_benefit_applicable_income_disregard.formula
    ):
        return benunit(name, period), childcare
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    additional = where(
        benunit(
            "meets_housing_benefit_additional_earnings_disregard_conditions", period
        )
        & hb_covers_additional_disregard(
            benunit, period, parameters, accommodation, childcare
        ),
        p.worker * WEEKS_IN_YEAR,
        0,
    )
    disregard = where(
        benunit("housing_benefit_on_passporting_benefit", period),
        net,
        standard + accommodation + additional,
    )
    return hb_apply_defined_for(benunit, period, name, disregard), childcare


def hb_segment_deductions(benunit, period, parameters, accommodation):
    """Return the earnings disregard, WTC disregard and childcare deduction
    for one full accommodation amount. Use annual overrides where present;
    otherwise apply each variable's defined_for condition."""
    disregard, childcare = hb_segment_earnings_disregard(
        benunit, period, parameters, accommodation
    )
    wtc_disregard = hb_segment_wtc_disregard(
        benunit,
        period,
        parameters,
        hb_capped_accommodation(benunit, period, accommodation),
        childcare,
    )
    return disregard, wtc_disregard, childcare


class housing_benefit_applicable_income_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applicable income disregards"
    documentation = (
        "Annual earnings disregards for Housing Benefit. The usual weekly "
        "standard is £25 for a lone parent, £10 for a couple and £5 for a "
        "single person. The model also applies the £20 special routes and can "
        "replace the standard with an assessed permitted-work disregard, "
        "retaining a higher lone-parent amount. From 5 October 2026 the "
        "working-age accommodation disregard uses the earnings left after the "
        "applied standard. The additional disregard is £17.10 a week in 2026 "
        "and requires both a work condition and enough net earnings to cover "
        "the other disregards, deductible childcare and the additional "
        "amount. The model disregards all net earnings on a passporting "
        "benefit and combines the earnings disregards across the "
        "accommodation rates' effective-date segments."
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
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2020/371/regulation/5/made",
        "https://www.legislation.gov.uk/nisr/2020/53/regulation/5/made",
    )

    def formula(benunit, period, parameters):
        return sum(
            hb_segment_earnings_disregard(benunit, period, parameters, accommodation)[0]
            * share
            for accommodation, share in hb_accommodation_segments(
                benunit, period, parameters
            )
        )
