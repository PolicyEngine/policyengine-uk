from decimal import Decimal, ROUND_CEILING

from policyengine_uk.model_api import *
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


PENCE_PER_POUND = 100
BASIS_POINTS_PER_UNIT = 10_000
# Leave room for two differences and the scaled taper in the exact integer
# range of binary64. The bound also makes the scaled candidates safe to form.
MAX_SCALED_OPERAND = 2**53 // (4 * BASIS_POINTS_PER_UNIT)


def _unique_scaled_value(amount, scale):
    """Recover a grid value only if it alone encodes to the original bits."""
    stored = np.asarray(amount)
    if stored.dtype.kind != "f":
        stored = stored.astype(np.float64)
    in_range = np.abs(stored) <= MAX_SCALED_OPERAND / scale
    scaled = np.rint(where(in_range, stored, 0).astype(np.float64) * scale)

    def encodes_as_stored(candidate):
        return (candidate / scale).astype(stored.dtype) == stored

    unique = (
        encodes_as_stored(scaled)
        & ~encodes_as_stored(scaled - 1)
        & ~encodes_as_stored(scaled + 1)
    )
    return where(in_range & unique, scaled, np.nan)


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
        "and minimum payable amount separately in each segment, then combine "
        "completed awards. Apply the payment minimum to the weekly award "
        "rounded to the nearest penny, with half pennies rounded up. "
        "Pay the unrounded award when it meets that test. Annual earnings, rent, "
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
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/61",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/129",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/68",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/69",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/78",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/13C",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/48",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/49",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/54",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/59",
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
        rent_less_meals = max_(
            0,
            benunit("benunit_rent", period)
            - benunit("housing_benefit_meals_deduction", period),
        )
        lha_eligible = benunit("LHA_eligible", period)
        eligible_rent = where(lha_eligible, benunit("LHA_cap", period), rent_less_meals)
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
        p = parameters(period).gov.dwp.housing_benefit
        withdrawal_rate = p.means_test.withdrawal_rate
        # The rounded weekly award is in whole pence. A fractional-penny
        # minimum reform therefore requires the next whole penny.
        minimum_weekly_pence = float(
            (Decimal(str(p.minimum_weekly_amount)) * PENCE_PER_POUND).to_integral_value(
                rounding=ROUND_CEILING
            )
        )
        payable_pence = (minimum_weekly_pence - 0.5) * WEEKS_IN_YEAR
        payable_threshold = payable_pence / PENCE_PER_POUND

        # Apply nearest-penny weekly rounding (half up) to each segment's
        # minimum test under SI 2006/213 reg 80(7), SI 2006/214 reg 61(6),
        # NI SR 2006/405 reg 78(8) and SR 2006/406 reg 59(7).
        # With no withdrawal, the maximum already represents the award.
        # A zero taper can promote its dtype without changing its value.
        maximum_threshold = np.asarray(
            payable_threshold, dtype=maximum_housing_benefit.dtype
        )
        maximum_below_minimum = max_(0, maximum_housing_benefit) < maximum_threshold

        rate_units = _unique_scaled_value(withdrawal_rate, BASIS_POINTS_PER_UNIT)
        use_exact_rate = 0 < rate_units <= BASIS_POINTS_PER_UNIT
        annual_income_pence = None
        if use_exact_rate:
            maximum_pence = _unique_scaled_value(
                eligible_rent, PENCE_PER_POUND
            ) - _unique_scaled_value(non_dep_deductions, PENCE_PER_POUND)
            applicable_pence = _unique_scaled_value(applicable_amount, PENCE_PER_POUND)
            annual_income_pence = _unique_scaled_value(income, PENCE_PER_POUND)

        def payable_award(income, income_pence):
            taper = max_(0, income - applicable_amount) * withdrawal_rate
            amount = max_(0, maximum_housing_benefit - taper)
            threshold = np.asarray(payable_threshold, dtype=amount.dtype)
            below_minimum = amount < threshold
            if use_exact_rate:
                # One comparison unit is a penny times a basis point.
                # The operands must all have an unambiguous encoding.
                excess_pence = max_(0, income_pence - applicable_pence)
                exact_award = (
                    maximum_pence * BASIS_POINTS_PER_UNIT - excess_pence * rate_units
                )
                exact_below = exact_award < payable_pence * BASIS_POINTS_PER_UNIT
                exact_available = (taper > 0) & ~np.isnan(exact_award)
                # Keep previously payable amounts at their original precision.
                # For a rescued award, pay the full reconstructed residual.
                amount = where(
                    exact_available & below_minimum & ~exact_below,
                    (exact_award / (PENCE_PER_POUND * BASIS_POINTS_PER_UNIT)).astype(
                        amount.dtype
                    ),
                    amount,
                )
                below_minimum = where(exact_available, exact_below, below_minimum)
            below_minimum = where(taper == 0, maximum_below_minimum, below_minimum)
            return where(below_minimum, 0, amount)

        segments = list(hb_accommodation_segments(benunit, period, parameters))
        if len(segments) == 1 or hb_uses_annual_override(
            benunit,
            period,
            "housing_benefit_applicable_income",
            housing_benefit_applicable_income.formula,
        ):
            return payable_award(income, annual_income_pence)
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
            rebuilt_income = hb_apply_defined_for(
                benunit,
                period,
                "housing_benefit_applicable_income",
                max_(
                    0,
                    income_before_deductions - disregard - wtc_disregard - childcare,
                ),
            )
            segment_income = where(retain_annual_income, income, rebuilt_income)
            segment_income_pence = None
            if use_exact_rate:
                # Decode retained income before selection widens its storage
                # type, and rebuilt income at the precision it already has.
                segment_income_pence = where(
                    retain_annual_income,
                    annual_income_pence,
                    _unique_scaled_value(rebuilt_income, PENCE_PER_POUND),
                )
            annual_award = annual_award + share * payable_award(
                segment_income, segment_income_pence
            )
        return annual_award
