from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income import (
    hb_income_before_deductions,
    housing_benefit_applicable_income,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income_disregard import (
    hb_segment_deductions,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_accommodation_segments,
    hb_apply_defined_for,
    hb_uses_annual_override,
)


def _payable_award(award, exact_pence, minimum):
    """Nothing where the weekly award, to the nearest penny, is below the
    minimum (regs 75 and 80(8)).

    ``award`` adds up 32-bit numbers, so one of exactly 49.5p a week can come
    out low. ``exact_pence`` is the same award worked out in whole pence a
    year, and decides whether it is payable."""
    # Rounding to a millionth of a penny removes only 64-bit noise.
    weekly = np.floor(np.round(exact_pence, 6) / WEEKS_IN_YEAR + 0.5) / 100
    return where(weekly < minimum, 0, max_(0, award))


class housing_benefit_entitlement(Variable):
    label = "Housing Benefit entitlement"
    documentation = (
        "The appropriate maximum Housing Benefit (the eligible rent less "
        "non-dependant deductions), less 65% of the excess of applicable "
        "income over the applicable amount. Where the Local Housing Allowance "
        "applies, the eligible rent is the maximum rent (LHA), which is the "
        "lower of the LHA rate and the rent, so the cap applies before the "
        "taper. When accommodation earnings disregards change within the "
        "fiscal year, calculate income floors, the Working Tax Credit "
        "disregard, childcare/earnings limits, the income threshold, taper "
        "and payment minimum separately in each segment, then combine "
        "completed awards. Pay nothing where the weekly award, to the "
        "nearest penny (half up), is below the 50p minimum, and the unrounded "
        "award otherwise. The regulations let a council round fractions of a "
        "penny where appropriate (reg 80(8)), and this assumes it does so "
        "before it tests the minimum. For the test, take the year's rent, "
        "meals, non-dependant deductions, income and applicable amount to the "
        "nearest penny, so 32-bit storage can't move an award across the "
        "line. Annual earnings, rent, "
        "ages and household status remain constant. Other parameters keep "
        "the model's annual convention. Supplied annual income/deductions "
        "and replacement formulas retain their normal override semantics. "
        "Apply in each segment any defined_for condition a reform author "
        "adds to applicable income, a disregard, the childcare deduction or "
        "its limit. "
        "Annual income intermediates are not period-specific assessments."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/130",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/70",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/71",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/80",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/50",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/51",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/56",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/129",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/68",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/69",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/48",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/49",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/54",
        "https://www.legislation.gov.uk/uksi/2026/753/regulation/1",
        "https://www.legislation.gov.uk/uksi/2026/978/regulation/2",
        "https://www.legislation.gov.uk/nisr/2026/157/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/56",
    )

    def formula(benunit, period, parameters):
        # Where a maximum rent (LHA) is determined, it is the eligible rent
        # (SI 2006/213 and SI 2006/214 reg 12D(2)(a); NI SR 2006/405 and
        # SR 2006/406 reg 13C(2)(a)). LHA_cap is the LHA rate or, where the
        # rent is lower, the rent (the cap rent: reg 13D(5); NI reg 14D(5)),
        # or the rent less meals after a rent officer's board and attendance
        # finding (reg 13C(5)(e), 13(7)). Otherwise charges for meals are not
        # eligible (reg 12B(2)(b) and Sch 1 paras 1(a)(i) and 2).
        rent = benunit("benunit_rent", period)
        meals = benunit("housing_benefit_meals_deduction", period)
        lha_eligible = benunit("LHA_eligible", period)
        lha_cap = benunit("LHA_cap", period)
        eligible_rent = where(lha_eligible, lha_cap, max_(0, rent - meals))
        # The appropriate maximum Housing Benefit is the eligible rent less
        # non-dependant deductions (SI 2006/213 reg 70, SI 2006/214 reg 50;
        # NI regs 68 and 48).
        non_dep_deductions = benunit("housing_benefit_non_dep_deductions", period)
        maximum_housing_benefit = eligible_rent - non_dep_deductions
        # 65% of the excess of income over the applicable amount is deducted
        # from the maximum (SSCBA 1992 s.130(3)(b), SI 2006/213 reg 71,
        # SI 2006/214 reg 51; NI: SSCB(NI)A 1992 s.129(3)(b), regs 69(b) and
        # 49(b)).
        applicable_amount = benunit("housing_benefit_applicable_amount", period)
        income = benunit("housing_benefit_applicable_income", period)
        hb = parameters(period).gov.dwp.housing_benefit
        withdrawal_rate = hb.means_test.withdrawal_rate
        minimum = hb.minimum_weekly_amount
        maximum_pence = where(
            lha_eligible,
            whole_pence(lha_cap),
            max_(0, whole_pence(rent) - whole_pence(meals)),
        ) - whole_pence(non_dep_deductions)

        def payable_award(assessed_income):
            taper = max_(0, assessed_income - applicable_amount) * withdrawal_rate
            excess_pence = whole_pence(assessed_income) - whole_pence(applicable_amount)
            return _payable_award(
                maximum_housing_benefit - taper,
                maximum_pence - max_(0, excess_pence) * withdrawal_rate,
                minimum,
            )

        segments = list(hb_accommodation_segments(benunit, period, parameters))
        if len(segments) == 1 or hb_uses_annual_override(
            benunit,
            period,
            "housing_benefit_applicable_income",
            housing_benefit_applicable_income.formula,
        ):
            return payable_award(income)
        income_before_deductions = hb_income_before_deductions(
            benunit, period, parameters
        )
        retain_annual_income = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        ) | benunit("housing_benefit_on_passporting_benefit", period)
        annual_award = benunit.empty_array()
        for accommodation, share in segments:
            disregard, wtc_disregard, childcare = hb_segment_deductions(
                benunit, period, parameters, accommodation
            )
            # Reg 40(2), Sch 5 para 56: each segment's own WTC disregard,
            # as for the annual income.
            segment_income = where(
                retain_annual_income,
                income,
                hb_apply_defined_for(
                    benunit,
                    period,
                    "housing_benefit_applicable_income",
                    max_(
                        0,
                        income_before_deductions
                        - disregard
                        - wtc_disregard
                        - childcare,
                    ),
                ),
            )
            annual_award = annual_award + share * payable_award(segment_income)
        return annual_award
