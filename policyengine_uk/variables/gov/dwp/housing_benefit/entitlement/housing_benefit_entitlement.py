from decimal import Decimal, ROUND_CEILING

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.LHA_cap import LHA_cap
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._hb_money import (
    BASIS_POINTS_PER_UNIT,
    HBMoney,
    PENCE_PER_POUND,
    scaled_encoding,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income import (
    hb_income_after_deductions,
    hb_income_before_deductions,
    hb_income_with_passports,
    housing_benefit_applicable_income,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income_disregard import (
    hb_segment_deductions,
    hb_segment_earnings_disregard,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_accommodation_segments,
    hb_apply_defined_for,
    hb_uses_annual_override,
)


def _eligible_rent(benunit, period):
    rent = HBMoney.from_amount(benunit("benunit_rent", period))
    meals = HBMoney.from_amount(benunit("housing_benefit_meals_deduction", period))
    rent_less_meals = (rent - meals).nonnegative()

    # LHA_cap uses the lesser of the stored rate and rent, so its result
    # retains the chosen operand's bits. Its board-and-attendance branch
    # subtracts meals first. Preserve those operands for the default formula.
    lha_eligible = benunit("LHA_eligible", period)
    cap_name = "LHA_cap"
    cap = benunit(cap_name, period)
    lha_cap = HBMoney.from_amount(cap)
    variable = benunit.simulation.tax_benefit_system.get_variable(cap_name)
    formula = variable.get_formula(period)
    if (
        formula is not None
        and formula.__code__ == LHA_cap.formula.__code__
        and not variable.is_neutralized
        and not is_supplied_input(benunit, cap_name, period, cap)
    ):
        board = benunit("housing_benefit_board_and_attendance_determination", period)
        board_rent = hb_apply_defined_for(benunit, period, cap_name, rent_less_meals)
        lha_cap = board_rent.where(board, lha_cap)._replace(native=cap)
    return lha_cap.where(lha_eligible, rent_less_meals)


def _payable_award(maximum, applicable, income, rate, rate_units, threshold):
    excess = (income - applicable).nonnegative()
    amount = max_(0, maximum.pounds - excess.pounds * rate)

    # An exact taper is in units of a penny times a basis point. A
    # zero withdrawal leaves the precise maximum even for a fractional rate.
    exact_taper = where(
        (np.asarray(rate) == 0) | (excess.pounds == 0), 0, excess.pence * rate_units
    )
    scale = PENCE_PER_POUND * BASIS_POINTS_PER_UNIT
    exact_award = maximum.pence * BASIS_POINTS_PER_UNIT - exact_taper
    exact = (np.abs(maximum.pence * BASIS_POINTS_PER_UNIT) <= 2**52) & (
        np.abs(exact_taper) <= 2**52
    )
    amount = where(exact, max_(0, exact_award / scale), amount)
    award = where(amount < threshold, 0, amount)

    # Multiple nominal pennies can share a storage value. Keep the
    # contributing route's native expression for those rows.
    ambiguous = maximum.ambiguous | ((np.asarray(rate) != 0) & excess.ambiguous)
    if ambiguous.any():
        taper = excess.native * rate
        native_amount = max_(0, maximum.native - taper)
        native_threshold = where(
            taper == 0,
            np.asarray(threshold, dtype=maximum.native.dtype),
            np.asarray(threshold, dtype=native_amount.dtype),
        )
        award = where(
            ambiguous, where(native_amount < native_threshold, 0, native_amount), award
        )
    return award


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
        eligible_rent = _eligible_rent(benunit, period)
        non_dep_deductions = HBMoney.from_amount(
            benunit("housing_benefit_non_dep_deductions", period)
        )
        maximum = eligible_rent - non_dep_deductions
        applicable = HBMoney.from_amount(
            benunit("housing_benefit_applicable_amount", period)
        )
        income_name = "housing_benefit_applicable_income"
        annual_native = benunit(income_name, period)
        p = parameters(period).gov.dwp.housing_benefit
        rate = p.means_test.withdrawal_rate
        rate_units, _ = scaled_encoding(rate, BASIS_POINTS_PER_UNIT)
        rate_units = where(
            (rate_units >= 0) & (rate_units <= BASIS_POINTS_PER_UNIT),
            rate_units,
            np.nan,
        )
        # Apply nearest-penny weekly rounding (half up) under SI 2006/213
        # reg 80(7), SI 2006/214 reg 61(6), NI SR 2006/405 reg 78(8) and
        # SR 2006/406 reg 59(7). A fractional-penny minimum requires the
        # next whole penny. Compare the unrounded amount with its half-penny
        # threshold so rounding is confined to the weekly minimum test.
        minimum_weekly_pence = float(
            (Decimal(str(p.minimum_weekly_amount)) * PENCE_PER_POUND).to_integral_value(
                rounding=ROUND_CEILING
            )
        )
        threshold = (minimum_weekly_pence - 0.5) * WEEKS_IN_YEAR / PENCE_PER_POUND

        def payable(income):
            return _payable_award(
                maximum, applicable, income, rate, rate_units, threshold
            )

        if hb_uses_annual_override(
            benunit, period, income_name, housing_benefit_applicable_income.formula
        ):
            return payable(HBMoney.from_amount(annual_native))

        before = hb_income_before_deductions(benunit, period, parameters, precise=True)
        segments = list(
            hb_accommodation_segments(benunit, period, parameters, precise=True)
        )
        disregard_name = "housing_benefit_applicable_income_disregard"
        if len(segments) == 1:
            # Use the standard annual childcare and WTC computations, but
            # combine the earnings disregards before their annual storage cast.
            accommodation, _ = segments[0]
            annual_disregard, _ = hb_segment_earnings_disregard(
                benunit, period, parameters, accommodation
            )
        else:
            annual_disregard = HBMoney.from_amount(benunit(disregard_name, period))
        wtc = HBMoney.from_amount(benunit("housing_benefit_wtc_disregard", period))
        childcare = HBMoney.from_amount(
            benunit("housing_benefit_applicable_income_childcare_element", period)
        )
        annual_income = hb_income_after_deductions(
            before, annual_disregard, wtc, childcare
        )
        annual_income = hb_apply_defined_for(
            benunit,
            period,
            income_name,
            hb_income_with_passports(benunit, period, annual_income),
        )._replace(native=annual_native)
        if len(segments) == 1:
            return payable(annual_income)

        retain_annual_income = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        ) | benunit("housing_benefit_on_passporting_benefit", period)
        annual_award = benunit.empty_array()
        for accommodation, share in segments:
            deductions = hb_segment_deductions(
                benunit, period, parameters, accommodation
            )
            income = hb_apply_defined_for(
                benunit,
                period,
                income_name,
                hb_income_after_deductions(before, *deductions),
            )
            segment_income = annual_income.where(retain_annual_income, income)
            annual_award = annual_award + share * payable(segment_income)
        return annual_award
