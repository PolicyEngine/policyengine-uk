from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import (
    exact_amount,
    exact_pence,
    exact_weekly_pence,
)
from policyengine_uk.utils.social_rent import rent_after_size_criteria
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
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_eligible_rent import (
    eligible_rent_pence,
)
from policyengine_uk.variables.household.income._householder_rent import (
    direct_rent_weights,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)


def _income_reduces_award(excess):
    """Whether any income above the applicable amount is left to taper."""
    # Rounding to a millionth of a penny removes only 64-bit noise.
    return np.round(excess, 6) > 0


def _non_dependant_deduction_may_be_too_high(benunit, period, parameters):
    """Whether the deductions may take off more than the law does."""
    person = benunit.members
    # A non-dependant under 25 with an award of income-related ESA, Income
    # Support or income-based JSA. The law deducts nothing on the last two, in
    # the assessment phase of the first, or on Universal Credit without earnings
    # after them (SI 2006/213 reg 74(8)). No input gives the phase, and an award
    # that the model has closed no longer exempts them.
    p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
    reported = add(
        person,
        period,
        ["esa_income_reported", "income_support_reported", "jsa_income_reported"],
    )
    young = (
        (person("household_benefits_individual_non_dep_deduction", period) > 0)
        & (person("age", period) < p.income_related_benefit_age_limit)
        & (person("is_on_income_related_esa", period) | (reported > 0))
    )
    young = benunit.max(person.household.sum(young)) > 0
    # Joint tenants share a deduction by their rents (reg 74(5)). Where unequal
    # rents are entered for families, not for each person, the model shares it by
    # the number of tenants, which is too much for one of them (#3642).
    tenants = benunit.any(person("is_liable_for_household_rent", period))
    rent = benunit("benunit_rent", period)
    even = benunit("share_of_household_rent", period) * household_total_over_families(
        benunit, rent, tenants
    )
    _, _, complete, _ = direct_rent_weights(benunit, period)
    # A difference under £1 a year is rounding.
    uneven = ~complete & (np.abs(rent - even) > 1)
    uneven = household_total_over_families(benunit, uneven, tenants) > 0
    return (young | (tenants & uneven)) & (
        benunit("housing_benefit_non_dep_deductions", period) > 0
    )


def _payable_award(pence, minimum):
    """The annual award, or nothing where the weekly award, to the nearest
    penny, is below the minimum (regs 75 and 80(8))."""
    # Rounding to a millionth of a penny removes only 64-bit noise.
    weekly = np.floor(np.round(pence, 6) / WEEKS_IN_YEAR + 0.5) / 100
    return where(weekly < minimum, 0, max_(0, pence / 100))


class housing_benefit_entitlement(Variable):
    label = "Housing Benefit entitlement"
    documentation = (
        "The appropriate maximum Housing Benefit (the eligible rent less "
        "non-dependant deductions), with social rent reduced for spare "
        "bedrooms before deductions, less 65% of the excess of applicable "
        "income over the applicable amount. Social rent is reduced only where "
        "no income is left above the applicable amount: above it the model may "
        "leave out a premium, component, child's amount or disregard, and the "
        "reduction could then take the award further from the law. It also "
        "stays unreduced where a deduction counts a non-dependant under 25 with "
        "an award of income-related ESA, Income Support or income-based JSA, or "
        "is shared by joint tenants whose families enter unequal rents. Where the Local Housing Allowance applies, the "
        "eligible rent is the maximum rent (LHA), which is the "
        "lower of the LHA rate and the rent, so the cap applies before the "
        "taper. When accommodation earnings disregards change within the "
        "fiscal year, calculate income floors, the Working Tax Credit "
        "disregard, childcare/earnings limits, the income threshold, taper "
        "and payment minimum separately in each segment, then combine "
        "completed awards. Pay nothing where the weekly award, to the "
        "nearest penny (half up), is below the 50p minimum, and the unrounded "
        "award otherwise. The regulations let a council round fractions of a "
        "penny where appropriate (reg 80(8)), and this assumes it does so "
        "before it tests the minimum. The model stores amounts as 32-bit "
        "numbers, so work the award out from the pence they stand for: whole "
        "pence, weekly amounts in whole pence, and a share of a whole-penny "
        "rent. An income after tax that isn't in whole pence counts as "
        "stored. Annual earnings, rent, "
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
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/B13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA",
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
        # Work in the pence that the stored 32-bit amounts stand for, so that
        # storage can't move an award across the minimum.
        rent = eligible_rent_pence(benunit, period)
        meals = exact_weekly_pence(benunit("housing_benefit_meals_deduction", period))
        rent_less_meals = max_(0, rent - meals)
        lha_rate = exact_weekly_pence(benunit("housing_benefit_LHA_rate", period))
        lha_cap = exact_pence(
            benunit("LHA_cap", period),
            where(
                benunit("housing_benefit_board_and_attendance_determination", period),
                rent_less_meals,
                min_(rent, lha_rate),
            ),
        )
        social = benunit.any(benunit.members("in_social_housing", period))
        non_lha_rent = rent_after_size_criteria(
            benunit, period, parameters, rent_less_meals, social, uc=False
        )
        lha_eligible = benunit("LHA_eligible", period)
        eligible_rent = where(lha_eligible, lha_cap, non_lha_rent)
        # A protected rent above the current rent counts either way.
        rent_before_reduction = where(
            lha_eligible, lha_cap, max_(non_lha_rent, rent_less_meals)
        )
        # The appropriate maximum Housing Benefit is the eligible rent less
        # non-dependant deductions (SI 2006/213 reg 70, SI 2006/214 reg 50;
        # NI regs 68 and 48).
        deductions = exact_weekly_pence(
            benunit("housing_benefit_non_dep_deductions", period)
        )
        # Social rent is reduced only where income doesn't reduce the award.
        # The award is then the reduced rent less deductions, the most that the
        # law can give, whatever premium, component, child's amount or disregard
        # the model leaves out (#2825, #3429, #3742): each only lowers income or
        # raises the applicable amount. A deduction that is too high breaks this.
        keeps_whole_rent = _non_dependant_deduction_may_be_too_high(
            benunit, period, parameters
        )
        # 65% of the excess of income over the applicable amount is deducted
        # from the maximum (SSCBA 1992 s.130(3)(b), SI 2006/213 reg 71,
        # SI 2006/214 reg 51; NI: SSCB(NI)A 1992 s.129(3)(b), regs 69(b) and
        # 49(b)).
        applicable_amount = exact_weekly_pence(
            benunit("housing_benefit_applicable_amount", period)
        )
        income = exact_pence(benunit("housing_benefit_applicable_income", period))
        hb = parameters(period).gov.dwp.housing_benefit

        def payable_award(assessed_income):
            excess = max_(0, assessed_income - applicable_amount)
            rent = where(
                keeps_whole_rent | _income_reduces_award(excess),
                rent_before_reduction,
                eligible_rent,
            )
            return _payable_award(
                rent - deductions - excess * hb.means_test.withdrawal_rate,
                hb.minimum_weekly_amount,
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
                # In pounds, as a reform's default income is, then in pence.
                100
                * hb_apply_defined_for(
                    benunit,
                    period,
                    "housing_benefit_applicable_income",
                    max_(
                        0,
                        income_before_deductions
                        - exact_amount(disregard)
                        - exact_amount(wtc_disregard)
                        - exact_amount(childcare),
                    ),
                ),
            )
            annual_award = annual_award + share * payable_award(segment_income)
        return annual_award
