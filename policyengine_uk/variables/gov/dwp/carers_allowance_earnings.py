import functools
import math
import types
from fractions import Fraction

from policyengine_uk.model_api import *
from policyengine_uk.utils.class_2 import class_2_contribution_weeks, class_2_liable
from policyengine_uk.utils.pence import (
    amount_pence,
    amount_pence_terms,
    neutralized,
    stored_pence,
    supplied,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee import (
    ni_class_1_employee,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee_additional import (
    ni_class_1_employee_additional,
)
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_employee_primary import (
    ni_class_1_employee_primary,
)

# The model's Class 1 variables, whose calculation _primary_class_1 works out
# exactly.
_CLASS_1 = (
    ni_class_1_employee,
    ni_class_1_employee_primary,
    ni_class_1_employee_additional,
)
# How their formulas read the amounts they depend on, which _primary_class_1
# uses to estimate the components: monthly income is a twelfth of the
# year's and directorship is read for the year.
_CLASS_1_READS = (
    ("ni_class_1_income", YEAR, FLOW),
    ("is_full_year_category_a_director", YEAR, STOCK),
)


def _earned(pence):
    """Pay or profit in whole pence, a fraction of a penny disregarded (reg. 5)."""
    return np.floor(pence)


# Arithmetic noise allowed on deductions reconstructed from an estimate.
_ESTIMATE_NOISE_PENCE = 1e-6


def _deducted(pence):
    """Round an estimated deduction up, allowing for floating-point noise."""
    return np.ceil(pence - _ESTIMATE_NOISE_PENCE)


def _ceil_pence(
    terms, share=1, *, estimate=None, exact_estimate=None, whole_estimate=None
):
    """Round once, retaining the supplied fractions and the decimal rate."""
    if len(terms) == 1 and share == 1 and estimate is None:
        return np.ceil(terms[0])
    total = sum(terms)
    if estimate is not None:
        total = total + estimate
    with np.errstate(under="ignore"):
        product = total * share
        rounded = np.ceil(product)
        magnitude = sum(np.abs(term) for term in terms)
        # Bound roundoff in the additions, conversion of the rate, and
        # multiplication. Only a product near an integer needs a second look.
        roundoff = (len(terms) + 2) * np.finfo(float).eps
        error = magnitude * abs(share) * roundoff
        has_amount = magnitude != 0
        if estimate is not None:
            has_fraction = np.zeros_like(estimate, dtype=bool)
            for term in terms:
                has_fraction |= term != np.rint(term)
            has_estimate = estimate != 0
            if exact_estimate is None:
                estimated_only = has_estimate & ~has_fraction
                rounded = where(estimated_only, _deducted(total), rounded)
                has_amount = has_amount & ~estimated_only
                error += where(has_fraction, _ESTIMATE_NOISE_PENCE, 0)
            else:
                # Here the allowance selects estimates to verify against
                # decimal policy, even when all supplied terms are whole pence.
                has_amount = has_amount | has_estimate
                error = error + where(
                    has_estimate,
                    _ESTIMATE_NOISE_PENCE + np.abs(estimate) * roundoff,
                    0,
                )
        nearest = np.rint(product)
        distance = np.abs(product - nearest)
        boundary = has_amount & np.isfinite(product) & (distance <= error)
    if share == 0 or not np.any(boundary):
        return rounded

    if whole_estimate is not None:
        whole = boundary & has_estimate & ~has_fraction
        if np.any(whole):
            whole = whole_estimate(whole, distance, error)
            rounded[whole] = nearest[whole]
            boundary &= ~whole
        if not np.any(boundary):
            return rounded

    rate = Fraction(str(share))
    numerator, denominator = rate.as_integer_ratio()
    # Even a sum that appears integral may contain a small fractional term.
    # On the genuinely integral rows, keep ordinary rational policy rates
    # vectorized and avoid overflow in the signed integer product.
    if abs(numerator) < 2**63 and denominator < 2**63:
        integer = boundary & (magnitude < 2**53)
        if estimate is not None:
            integer &= estimate == 0
        integer &= np.abs(total) < 2**63 // abs(numerator)
        for term in terms:
            integer &= term == np.rint(term)
        quotient, remainder = np.divmod(
            total[integer].astype(np.int64) * numerator, denominator
        )
        rounded[integer] = quotient + (remainder != 0)
        boundary &= ~integer

    for row in np.flatnonzero(boundary):
        exact = sum(Fraction(float(term[row])) for term in terms)
        if estimate is not None:
            exact += (
                exact_estimate(row)
                if exact_estimate is not None
                else Fraction(float(estimate[row]))
            )
        rounded[row] = math.ceil(exact * rate)
    return rounded


@functools.cache
def _model_class_1():
    """The model's Class 1 variables, as the model defines them."""
    return tuple(variable() for variable in _CLASS_1)


def _how_calculated(variable):
    """What, besides its formulas, decides how policyengine-core calculates
    ``variable``."""
    return (
        variable.entity.key,
        variable.definition_period,
        variable.value_type,
        variable.quantity_type,
        variable.default_value,
        variable.end,
        variable.adds,
        variable.subtracts,
        variable.defined_for,
        variable.is_neutralized,
    )


def _global_names(code):
    """The global names ``code``, and the code nested in it, can read."""
    names = set(code.co_names)
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            names |= _global_names(constant)
    return names


def _same_formula(formula, model_formula):
    """Whether ``formula`` calculates as ``model_formula`` does: the same
    code, reading the same values of the globals it names, with the same
    defaults and closure. Either may be None, for no formula."""
    if formula is None or model_formula is None:
        return formula is model_formula
    absent = object()
    try:
        cells = [
            (cell.cell_contents, model_cell.cell_contents)
            for cell, model_cell in zip(
                formula.__closure__ or (), model_formula.__closure__ or ()
            )
        ]
    except ValueError:
        # An empty cell.
        return False
    return (
        formula.__code__ == model_formula.__code__
        and formula.__defaults__ == model_formula.__defaults__
        and formula.__kwdefaults__ == model_formula.__kwdefaults__
        and all(value is model_value for value, model_value in cells)
        and all(
            formula.__globals__.get(name, absent)
            is model_formula.__globals__.get(name, absent)
            for name in _global_names(formula.__code__)
        )
    )


def _class_1_annual_basis(variables):
    return all(
        name in variables
        and variables[name].definition_period == definition_period
        and variables[name].quantity_type == quantity_type
        for name, definition_period, quantity_type in _CLASS_1_READS
    )


def _uses_model_class_1(person, model_variable, month):
    simulation = person.simulation
    name = model_variable.name
    variable = simulation.tax_benefit_system.variables.get(name)
    return (
        variable is not None
        and _how_calculated(variable) == _how_calculated(model_variable)
        and not neutralized(simulation, variable, month)
        and not supplied(person, name, month)
        and _same_formula(
            variable.get_formula(month), model_variable.get_formula(month)
        )
    )


def _class_1_calculated(person, period):
    """Whether each Class 1 month uses the model's original calculation."""
    variables = person.simulation.tax_benefit_system.variables
    liability = variables["ni_liable"]
    return (
        liability.definition_period == YEAR
        and liability.quantity_type == STOCK
        and _class_1_annual_basis(variables)
        and all(
            _uses_model_class_1(person, model_variable, month)
            for model_variable in _model_class_1()
            for month in period.get_subperiods(MONTH)
        )
    )


def _class_1_estimates(class_1, income, director, *, exact=False):
    """The standard primary and additional contributions in monthly pence."""

    def policy_value(value):
        return Fraction(str(value)) if exact else value

    larger = max if exact else max_
    smaller = min if exact else min_
    scale = class_1.employee_scale
    # Apply the weekly thresholds on the annual pence basis before dividing
    # the contributions over the months.
    primary_threshold = (
        policy_value(scale.components[1].threshold) * WEEKS_IN_YEAR * 100
    )
    upper_limit = policy_value(scale.components[2].threshold) * WEEKS_IN_YEAR * 100
    above_upper = larger(income - upper_limit, 0)
    primary = policy_value(scale.components[1].rate) * (
        larger(income - primary_threshold, 0) - above_upper
    )
    additional = policy_value(scale.components[2].rate) * above_upper

    directors = class_1.directors.full_year_category_a_2022_23
    if directors.in_effect:
        rates = [policy_value(rate) for rate in directors.employee_scale.rates]
        thresholds = [
            policy_value(t) * 100 for t in directors.employee_scale.thresholds
        ]
        director_primary = rates[1] * smaller(
            larger(income - thresholds[1], 0), thresholds[2] - thresholds[1]
        )
        director_additional = rates[2] * larger(income - thresholds[2], 0)
        if exact:
            if director:
                primary, additional = director_primary, director_additional
        else:
            primary = where(director, director_primary, primary)
            additional = where(director, director_additional, additional)
    return primary / MONTHS_IN_YEAR, additional / MONTHS_IN_YEAR


def _primary_class_1(person, period, parameters, *, deduct=False):
    """Reconstruct the model's Class 1 estimate in float64 pence."""
    name = "ni_class_1_employee"
    stored = person(name, period)
    income = amount_pence(person, "ni_class_1_income", period)
    director = person("is_full_year_category_a_director", period)
    liable = person("ni_liable", period) > 0
    months = [
        parameters(month).gov.hmrc.national_insurance.class_1
        for month in period.get_subperiods(MONTH)
    ]
    estimate = sum(
        sum(_class_1_estimates(class_1, income, director)) for class_1 in months
    )
    estimate *= liable
    # A larger disagreement means that this reconstruction no longer
    # matches the model's estimate. Keep the existing storage check.
    ni_income = np.abs(person("ni_class_1_income", period))
    with np.errstate(under="ignore"):
        tolerance = 100 * (
            np.spacing(ni_income).astype(np.float64)
            + 64 * np.spacing(np.abs(stored)).astype(np.float64)
        )
    agrees = np.abs(np.asarray(stored, dtype=np.float64) * 100 - estimate) <= tolerance
    if deduct:
        rounded = _ceil_class_1_estimate(
            (),
            where(agrees, estimate, 0),
            income,
            director,
            [(class_1, liable, (0, 1)) for class_1 in months],
        )
        if np.all(agrees):
            return rounded
        return where(agrees, rounded, _deducted(amount_pence(person, name, period)))
    return where(agrees, estimate, amount_pence(person, name, period))


def _class_1_deduction(person, period, parameters):
    """Keep supplied contributions separate from arithmetic noise in estimates."""
    name = "ni_class_1_employee"
    simulation = person.simulation
    variables = simulation.tax_benefit_system.variables
    combined = variables[name]
    combined_amount = person(name, period)
    if supplied(person, name, period) or neutralized(simulation, combined, period):
        return np.ceil(stored_pence(combined_amount))
    if _class_1_calculated(person, period):
        return _primary_class_1(person, period, parameters, deduct=True)
    if combined.definition_period != MONTH or combined.quantity_type != FLOW:
        return _ceil_pence(amount_pence_terms(person, name, period))

    model_combined, *model_parts = _model_class_1()
    annual_basis = _class_1_annual_basis(variables)
    if annual_basis:
        income = amount_pence(person, "ni_class_1_income", period)
        director = person("is_full_year_category_a_director", period)

    estimate = np.zeros_like(combined_amount, dtype=np.float64)
    terms = []
    estimated_months = []
    for month in period.get_subperiods(MONTH):
        if not _uses_model_class_1(person, model_combined, month):
            terms.extend(amount_pence_terms(person, name, month))
            continue

        # Core applies liability when calculating the combined variable.
        # A supplied combined value has already taken the preceding branch.
        liable = simulation.calculate("ni_liable", month, map_to="person") > 0
        if annual_basis:
            class_1 = parameters(month).gov.hmrc.national_insurance.class_1
            estimates = _class_1_estimates(class_1, income, director)
        else:
            estimates = (None, None)
        estimated_parts = []
        for i, (model_part, calculated) in enumerate(zip(model_parts, estimates)):
            if _uses_model_class_1(person, model_part, month):
                if annual_basis:
                    estimated_parts.append(i)
                else:
                    # A reform changed the estimate's basis. Keep the
                    # amount Core calculated and its estimate treatment.
                    calculated = amount_pence(person, model_part.name, month)
                estimate += where(liable, calculated, 0)
            else:
                terms.extend(
                    where(liable, part, 0)
                    for part in amount_pence_terms(person, model_part.name, month)
                )

        if estimated_parts:
            estimated_months.append((class_1, liable, estimated_parts))

    if not annual_basis:
        return _ceil_pence(terms, estimate=estimate)
    if not estimated_months:
        return _ceil_pence(terms)

    return _ceil_class_1_estimate(terms, estimate, income, director, estimated_months)


def _class_1_estimate_step(estimated_months):
    """A common grid in pence for estimates on whole-penny NI income."""
    denominator = 1
    for class_1, _, parts in estimated_months:
        ordinary = class_1.employee_scale.components[1:3]
        scales = [
            (
                [component.threshold for component in ordinary],
                [component.rate for component in ordinary],
                WEEKS_IN_YEAR * 100,
            )
        ]
        directors = class_1.directors.full_year_category_a_2022_23
        if directors.in_effect:
            scale = directors.employee_scale
            scales.append((scale.thresholds[1:3], scale.rates[1:3], 100))
        for thresholds, rates, factor in scales:
            thresholds = [Fraction(str(threshold)) * factor for threshold in thresholds]
            rates = [Fraction(str(rate)) / MONTHS_IN_YEAR for rate in rates]
            for i in parts:
                denominator = math.lcm(denominator, rates[i].denominator)
                for threshold in thresholds[i:]:
                    denominator = math.lcm(
                        denominator, (rates[i] * threshold).denominator
                    )
    return Fraction(1, denominator)


def _ceil_class_1_estimate(terms, estimate, income, director, estimated_months):
    """Use decimal policy to resolve Class 1 near a whole-penny boundary."""

    def exact_estimate(row):
        row_income = Fraction(float(income[row]))
        total = 0
        for class_1, liable, estimated_parts in estimated_months:
            if liable[row]:
                parts = _class_1_estimates(
                    class_1, row_income, director[row], exact=True
                )
                total += sum(parts[i] for i in estimated_parts)
        return total

    def whole_estimate(rows, distance, error):
        rows &= income == np.rint(income)
        if np.any(rows):
            # Whole-penny income and supplied terms put the exact total on
            # this grid. If only the nearest penny fits in the roundoff
            # interval, resolve the rows together.
            half_step = float(_class_1_estimate_step(estimated_months) / 2)
            rows &= distance + error < half_step
        return rows

    return _ceil_pence(
        terms,
        estimate=estimate,
        exact_estimate=exact_estimate,
        whole_estimate=whole_estimate,
    )


class carers_allowance_earnings(Variable):
    value_type = float
    entity = Person
    label = "earnings for the Carer's Allowance earnings limit"
    documentation = (
        "Net earnings from employment and self-employment, as the Carer's "
        "Allowance gainful-employment test counts them (Computation of "
        "Earnings Regulations 1996), less a share of the person's pension "
        "contributions: one half in law (regs. 10(4)(b) and 13(4)(c)), read "
        "from gov.dwp.carers_allowance.pension_contribution_deduction_rate. "
        "A trading loss counts as nil.\n\n"
        "Employment (reg. 10(4)): gross pay less the income tax and primary "
        "Class 1 contributions deducted from it. The law deducts the tax "
        "actually withheld. The model approximates Class 1 using its own "
        "annualised thresholds. It estimates PAYE on a standard code as if "
        "pay were the person's only income "
        "(pay less net-pay pension contributions and the personal allowance, "
        "at rest-of-UK or Scottish rates). That also avoids a circularity, "
        "since Carer's Allowance is itself taxable, and makes unearned income "
        "irrelevant here by assumption.\n\n"
        "Self-employment (regs. 13(4) and 14): trading profit less a notional "
        "income tax at the basic rate (the Scottish basic rate for a Scottish "
        "taxpayer) on the profit above the full personal allowance, and Class 4 "
        "contributions, where payable, at the main rate on the profit between "
        "the lower and upper profits limits. Regulation 14(1) deducts the personal reliefs "
        "the claimant is entitled to, with no reduction for any allowance the "
        "pay uses, and capital expenditure is not deducted (reg. 13(6)(a)). "
        "Until 6 April 2024 reg. 14(2)(a) also deducted the Class 2 "
        "contributions payable on the chargeable profit; that paragraph was "
        "omitted. The model's compulsory Class 2 rate is zero from 2024-25. "
        "Class 2 uses ni_liable's annual approximation of the "
        "exemption after the week a person reaches State Pension age. Class "
        "4 uses ni_class_4_liable. Reaching State Pension age during the tax "
        "year leaves that year's contributions payable.\n\n"
        "Within the model's annual earnings approximation, a fraction of a "
        "penny counts in the claimant's favour (reg. 5). The model takes pay "
        "and profit down to a whole penny and rounds the calculated "
        "deductions (notional tax, Class 4 and Class 2, and half of pension "
        "contributions) up to one. The law uses the PAYE and Class 1 amounts "
        "actually deducted. The model also rounds its annual estimates for "
        "these deductions up to the penny. It calculates net earnings in "
        "double precision pence from values stored in single precision. It "
        "reads explicit totals as stored and reconstructs sums it calculates "
        "from their components, such as pay, pension contributions and NI "
        "income. For Class 1, it recalculates the model's own estimates in "
        "double precision. It reads an annual combined Class 1 override "
        "when present. Otherwise it sums monthly amounts, including the "
        "allocations of annual component inputs, before rounding the "
        "deduction up once. The model holds each pension programme as one "
        "amount for the year, so it "
        "deducts half of the year's total, rounded up once. The original "
        "decimal input is unavailable to this formula after single-precision "
        "storage. For example, £131,072.01 and £131,072.02 both store as "
        "£131,072.015625. This can change the net earnings and the award "
        "when a penny would decide entitlement.\n\n"
        "The Scottish Carer Support Payment reads these earnings too "
        "(carer_support_payment_pre_couple_limit): SSI 2023/302 Schedule 2 has "
        "the same rounding rule (para. 4) and net earnings and profit (paras. 9 "
        "and 12). The model averages annual earnings over 52 weeks to "
        "approximate earnings in the week preceding the award week under "
        "regulation 14. The estimate omits care charges under Schedule 2 "
        "paragraph 15 and the Scottish earnings disregards. The GB calculation "
        "also omits care charges and the Schedule 1 disregards."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 5",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/5",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 10(4)",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/10",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 13",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/13",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 14",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/14",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 11(7)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/11",
        ),
        dict(
            title="Social Security (Contributions) Regulations 2001 reg. 91(a)",
            href="https://www.legislation.gov.uk/uksi/2001/1004/regulation/91",
        ),
    ]

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc
        income_tax = p.income_tax
        class_4 = p.national_insurance.class_4
        scottish = person("pays_scottish_income_tax", period)
        personal_allowance = income_tax.allowances.personal_allowance.amount

        # Recover pence and fractions where storage distinguishes them. Floor
        # pay and profit, and round up deductions in the claimant's favour.
        # Scales and thresholds are in pounds.

        # Employment: PAYE on the pay alone (reg. 10(4)(a)).
        pay = _earned(amount_pence(person, "employment_income", period))
        employee_pension = amount_pence(
            person, "employee_pension_contributions", period
        )
        taxable_pay = max_(0, pay - employee_pension) / 100
        pay_tax = where(
            scottish,
            income_tax.rates.scotland.rates.calc(
                max_(0, taxable_pay - personal_allowance)
            ),
            income_tax.rates.uk.calc(max_(0, taxable_pay - personal_allowance)),
        )

        # Self-employment: notional basic-rate tax and main-rate Class 4
        # (reg. 14(1)-(2)). The tax is on the profit as if it were the only
        # income, less the full personal allowance.
        profit = _earned(
            stored_pence(max_(0, person("self_employment_income", period)))
        )
        profit_pounds = profit / 100
        # The basic rate is the first band of the rest-of-UK scale (ITA 2007
        # s. 6(2)). The Scottish basic rate is the second bracket of the
        # Scottish scale, after the starter rate; read it from the parameter
        # tree, which keeps the null starter bracket of years before 2018-19 in
        # place. The scale at an instant drops null brackets, so its index 1
        # was the higher rate in 2016-17 and 2017-18.
        scottish_scale = person.simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates
        basic_rate = where(
            scottish,
            scottish_scale.brackets[1].rate(period.start),
            income_tax.rates.uk.rates[0],
        )
        trading_tax = basic_rate * max_(0, profit_pounds - personal_allowance)
        trading_class_4 = (
            person("ni_class_4_liable", period)
            * class_4.contribution_scale.components[1].rate
            * max_(
                0,
                min_(profit_pounds, class_4.contribution_scale.components[2].threshold)
                - class_4.contribution_scale.components[1].threshold,
            )
        )
        # Reg. 14(2)(a), omitted from 6 April 2024: the Class 2 contributions
        # payable on the chargeable profit (SSCBA 1992 s. 11), on the
        # profit itself rather than ni_class_2's base after capital
        # allowances. The model's compulsory Class 2 rate is zero from 2024-25.
        class_2 = p.national_insurance.class_2
        trading_class_2 = (
            person("ni_liable", period)
            * class_2_liable(profit_pounds, class_2)
            * class_2.flat_rate
            * class_2_contribution_weeks(period.start.year)
        )

        # Regs. 10(4)(b) and 13(1)(b)(ii), (4)(c) and (10)(b): one half of
        # pension contributions and premiums. The model holds each programme
        # as one amount for the year, not the payments the law halves one by
        # one, so the half is of the year's total, rounded up once. The total
        # is pension_contributions, whether entered or summed from its
        # programmes (and theirs).
        pension_share = parameters(
            period
        ).gov.dwp.carers_allowance.pension_contribution_deduction_rate
        contributions = amount_pence_terms(person, "pension_contributions", period)
        net = (
            pay
            - _deducted(pay_tax * 100)
            - _class_1_deduction(person, period, parameters)
            + profit
            - _deducted(trading_tax * 100)
            - _deducted(trading_class_4 * 100)
            - _deducted(trading_class_2 * 100)
            - _ceil_pence(contributions, pension_share)
        )
        return max_(0, net) / 100
