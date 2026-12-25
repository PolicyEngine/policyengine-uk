from functools import wraps

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.household.demographic.country import Country

HB_STATUTORY_PAY = [
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
]


def without_excluded_basic_income(*, ctr=False):
    """Price both the tax deduction and net earnings on the same inputs.

    Remove the payment before allocating tax between wages, counted income
    and disregarded sources. Keep supplied tax and payroll reports intact.
    """

    def decorate(assessment):
        @wraps(assessment)
        def evaluate(benunit, period, parameters, *args):
            bi = parameters(period).gov.contrib.ubi_center.basic_income
            switches = bi.interactions
            if (
                switches.include_in_means_tests
                or not switches.include_in_taxable_income
            ):
                return assessment(benunit, period, parameters, *args)

            amount = benunit.members("basic_income", period)
            if not amount.any():
                return assessment(benunit, period, parameters, *args)
            retained = np.zeros_like(amount)
            if ctr:
                # Scotland and Wales assess working-age claims separately.
                devolved = benunit("council_tax_reduction_devolved_working_age", period)
                retained = where(benunit.project(devolved), amount, 0)
                if np.array_equal(amount, retained):
                    return assessment(benunit, period, parameters, *args)

            def adjusted(person, period):
                # This callback runs inside the original formula. Keep its
                # calculation stack so enum inputs stay encoded (Simulation.calculate).
                person.simulation.tracer = benunit.simulation.tracer
                units = person.simulation.populations["benunit"]
                return assessment(units, period, parameters, *args)

            return person_variable_with_inputs(
                benunit.simulation, period, {"basic_income": retained}, adjusted
            )

        return evaluate

    return decorate


def _legacy_payroll_report(
    person,
    period,
    parameters,
    statutory_pay_is_earnings,
    pension_contribution_deduction_rate,
):
    """Return each report and whether it applies to both income and earnings."""
    reported = person("employment_income_tax_paid", period)
    valid_report = np.isfinite(reported) & (reported >= 0)
    if not valid_report.any():
        return reported, valid_report

    has_earnings = person("employment_income", period) > 0
    statutory_pay = person("employment_benefits", period)
    if statutory_pay_is_earnings:
        has_earnings |= statutory_pay > 0
    else:
        # Income Support counts each payment separately as other income,
        # even when the employment_benefits aggregate is overridden.
        has_earnings &= statutory_pay == 0
        for payment in HB_STATUTORY_PAY:
            has_earnings &= person(payment, period) == 0
    country = person.household("country", period)
    in_great_britain = (
        (country == Country.ENGLAND)
        | (country == Country.SCOTLAND)
        | (country == Country.WALES)
    )
    # Keep the existing split where trade also contributes to earnings.
    can_use_report = (
        has_earnings
        & (person("self_employment_income", period) == 0)
        & in_great_britain
        & valid_report
    )
    if not can_use_report.any():
        return reported, can_use_report

    if statutory_pay_is_earnings:
        # Pension-age HB reg 27 keeps Pension Credit's assessment. A report
        # would reduce only the extra earnings disregard on this route.
        savings_credit_only = person.benunit(
            "housing_benefit_pension_age_regulations_apply", period
        ) & person.benunit("in_receipt_of_savings_credit_only", period)
        can_use_report &= ~savings_credit_only

    # The applicable-income estimate can include tax on other income and
    # charges caused by earnings. In that case keep both estimates, so a
    # report cannot reduce just the earnings disregard.
    p = parameters(period)
    other_tax = (person("income_tax_charges", period) != 0) | (
        person("legacy_means_test_uncounted_income_tax_without_earnings", period) != 0
    )
    for component in p.gov.hmrc.income_tax.adjusted_net_income_components:
        if component != "taxable_employment_income":
            other_tax |= person(component, period) != 0
    if p.gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        other_tax |= person("basic_income", period) != 0
    # Limit both uses of the report to the person's remaining earnings.
    # HB counts the individual statutory payments in applicable income,
    # even if the employment_benefits aggregate has been overridden.
    earnings = person("employment_income", period)
    if statutory_pay_is_earnings:
        earnings = earnings + add(person, period, HB_STATUTORY_PAY)
    class_1 = add(person, period, ["ni_class_1_employee"])
    pension = (
        person("pension_contributions", period) * pension_contribution_deduction_rate
    )
    remaining = max_(0, earnings - class_1 - pension)
    return min_(reported, remaining), can_use_report & ~other_tax


def legacy_applicable_income_tax(
    benunit,
    period,
    parameters,
    pension_contribution_deduction_rate,
    statutory_pay_is_earnings,
    estimated_tax=None,
):
    """Claimant and partner's tax deduction for HB or Income Support.

    ``estimated_tax`` takes a mask of people and returns each benefit unit's
    estimated deduction for them. Housing Benefit passes one that adjusts the
    tax on Part 2 capital income.
    """
    person = benunit.members
    members = person("is_claimant_or_partner", period)
    if estimated_tax is None:
        estimate = person("legacy_means_test_deducted_income_tax", period)

        def estimated_tax(people):
            return benunit.sum(estimate * people)

    reported, use_report = _legacy_payroll_report(
        person,
        period,
        parameters,
        statutory_pay_is_earnings,
        pension_contribution_deduction_rate,
    )
    # A report by someone outside the assessment changes nothing.
    use_report = use_report & members
    # With estimates alone, a Step 7 charge can move between the two
    # partners, so floor only their combined deduction. A report replaces its
    # person's whole estimate, and the floor then stops a partner's negative
    # estimate from cancelling tax withheld from that person's pay.
    estimated = max_(0, estimated_tax(members & ~use_report))
    return estimated + benunit.sum(where(use_report, reported, 0))


def person_net_earnings(
    person,
    period,
    pension_contribution_deduction_rate,
    statutory_pay_is_earnings=True,
    *,
    use_reported_employment_tax=False,
    parameters=None,
):
    """A person's net earnings under the legacy means tests' earnings rules.

    HB Regs 2006 reg 35(1) includes "any remuneration or profit derived from
    that employment"; reg 35(1)(i) expressly includes statutory sick, maternity
    and paternity pay. The model's employee earnings components are
    employment_income and employment_benefits (SSP, SMP and SPP). Retaining
    that statutory-pay aggregate also retains simulation and reform overrides.
    Reg 35(2) excludes occupational pensions and expenses wholly, exclusively
    and necessarily incurred in the employment. The self_employment_income
    component is profit under reg 38, with losses
    prevented from offsetting another employment's earnings by reg 38(10).

    Reg 36(3) deducts "income tax", "primary Class 1 contributions" and
    "one-half" of occupational and personal pension contributions. Pension-age
    HB Regs 2006 reg 35(1)(h)-(i) and reg 36(2) apply the same rules to the
    statutory pay represented here. Class 2 and 4 contributions are deducted
    from self-employment profit under reg 38. Each scheme passes its own
    pension-contribution deduction rate.

    Income Support passes statutory_pay_is_earnings=False: IS Regs 1987 reg
    35(2)(b) excludes remuneration paid in respect of periods throughout which
    the claimant is on specified parental leave or absent because of illness;
    reg 40(1) treats it as income other than earnings. Earnings are then
    employment income and self-employment profit only. Reg 36(3)(a)(ii)
    deducts Class 1 actually deducted from earnings; Schedule 9 paragraph 4
    separately allows deductions against sick/leave pay. Without payroll
    detail, the model approximates the split using the non-statutory share
    of the Class 1 base (ni_class_1_income). Pension
    contributions are not split between earnings and sick/leave pay.

    The fallback tax-attribution approximation uses earnings' share of an
    explicit raw income base including statutory pay, before losses, and tax
    before the Winter Fuel Payment charge. This is independent of the income
    tax definition of total_income and its component list. Benefits in kind
    are not earnings (reg 35(2)(a)), but PAYE collects the tax on them from
    the employment's pay, so they count with earnings in that share and in
    the base, though not in the earnings themselves. Housing Benefit
    (housing_benefit_net_earnings), Council Tax Reduction
    (council_tax_reduction_net_earnings) and Income Support
    (income_support_net_earnings) use these deductions. In Great Britain,
    HB and IS use reported payroll tax only when the same report replaces
    the person's estimated tax in applicable income. Other taxable income
    or charges included in the estimate leave both estimates in place.
    Council Tax Reduction uses the estimate in this helper. In Wales and
    Scotland, the working-age schemes take Universal Credit recipients'
    earnings from Universal Credit, including any qualifying payroll report.
    """
    employment_income = person("employment_income", period)
    self_employment_income = person("self_employment_income", period)
    # HB Regs 2006 reg 35(1)(i); pension age reg 35(1)(h)-(i):
    # employment_benefits contains statutory sick, maternity and paternity pay.
    statutory_pay = person("employment_benefits", period)
    earnings = max_(employment_income, 0) + max_(self_employment_income, 0)
    if statutory_pay_is_earnings:
        earnings = earnings + statutory_pay
    # Preserve the existing raw-income tax attribution independently of the
    # income tax definition of total_income. Floor each raw component before
    # summing, so that a loss cannot drop or inflate earnings' share of tax.
    # Occupational pensions and investment income belong only in this tax
    # denominator, not in the earnings defined by regs 35 and 38. Statutory
    # pay is in the denominator either way: it is taxed with wages.
    income_before_losses = statutory_pay + sum(
        max_(person(component, period), 0)
        for component in [
            "employment_income",
            "private_pension_income",
            "social_security_income",
            "self_employment_income",
            "property_income",
            "savings_interest_income",
            "other_investment_income",
            "dividend_income",
            "miscellaneous_income_before_trading_allowance",
        ]
    )
    # A taxed basic income bears its share of the tax (reform only).
    if person.simulation.tax_benefit_system.parameters(
        period
    ).gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        income_before_losses = income_before_losses + max_(
            person("basic_income", period), 0
        )
    # Benefits in kind are taxed with the pay but are not earnings.
    benefits_in_kind = person("benefits_in_kind", period)
    income_before_losses = income_before_losses + benefits_in_kind
    taxed_with_earnings = earnings + benefits_in_kind
    earnings_share = np.divide(
        taxed_with_earnings,
        income_before_losses,
        out=np.zeros_like(taxed_with_earnings),
        where=income_before_losses > 0,
    )
    # Tax before the winter fuel payment charge: the charge recovers a
    # payment and is not deducted from earnings.
    tax = person("income_tax_before_winter_fuel_payment_charge", period)
    income_tax = tax * min_(earnings_share, 1)
    if use_reported_employment_tax:
        reported, use_report = _legacy_payroll_report(
            person,
            period,
            parameters,
            statutory_pay_is_earnings,
            pension_contribution_deduction_rate,
        )
        income_tax = where(use_report, reported, income_tax)
    if statutory_pay_is_earnings:
        national_insurance = add(
            person, period, ["ni_class_1_employee", "ni_class_2", "ni_class_4"]
        )
    else:
        # Approximate the wages' Class 1 deduction by the non-statutory share.
        # This is not a separate payroll calculation on wages alone.
        class_1_income = person("ni_class_1_income", period)
        statutory_pay_share = np.divide(
            statutory_pay,
            class_1_income,
            out=np.ones_like(class_1_income),
            where=class_1_income > 0,
        )
        class_1 = add(person, period, ["ni_class_1_employee"]) * max_(
            1 - statutory_pay_share, 0
        )
        national_insurance = class_1 + add(person, period, ["ni_class_2", "ni_class_4"])
    pension_contributions = (
        person("pension_contributions", period) * pension_contribution_deduction_rate
    )
    return max_(
        earnings - income_tax - national_insurance - pension_contributions,
        0,
    )
