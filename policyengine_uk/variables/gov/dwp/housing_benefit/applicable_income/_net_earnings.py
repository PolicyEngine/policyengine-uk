from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_tax import calculated_tax
from policyengine_uk.utils.supplied_inputs import set_model_value
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    trust_payment_tax,
)
from policyengine_uk.variables.household.demographic.country import Country

HB_STATUTORY_PAY = [
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
]

# Taxable income other than earnings that the legacy means tests count. A test
# that leaves some of it out takes that off in counted_income_changes.
# Miscellaneous income and rent for letting part of the home are added
# separately.
COUNTED_TAXABLE_INCOME = ("taxable_pension_income", "taxable_social_security_income")


def _legacy_payroll_report(
    person,
    period,
    parameters,
    statutory_pay_is_earnings,
    pension_contribution_deduction_rate,
    trade_taxed_separately=False,
):
    """Return each report and whether it replaces the estimated tax on pay.

    Other taxable income does not decide this: the report still gives the
    tax deducted from the pay (HB Regs 2006 reg 36(3)(a)). Set
    ``trade_taxed_separately`` where the scheme charges a trade its own
    notional tax, so that a trade does not rule out the report either.
    """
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
    can_use_report = has_earnings & in_great_britain & valid_report
    if not trade_taxed_separately:
        # Keep the existing split where trade also contributes to earnings.
        can_use_report &= person("self_employment_income", period) == 0
    if not can_use_report.any():
        return reported, can_use_report

    if statutory_pay_is_earnings:
        # Pension-age HB reg 27 keeps Pension Credit's assessment. A report
        # would reduce only the extra earnings disregard on this route.
        savings_credit_only = person.benunit(
            "housing_benefit_pension_age_regulations_apply", period
        ) & person.benunit("in_receipt_of_savings_credit_only", period)
        can_use_report &= ~savings_credit_only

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
    if trade_taxed_separately:
        # Half the pension contributions can come off a trade's profit
        # instead. Only what the profit cannot cover uses up the pay.
        profit = max_(0, person("self_employment_income", period))
        pension = max_(0, pension - profit)
    remaining = max_(0, earnings - class_1 - pension)
    return min_(reported, remaining), can_use_report


def _income_tax_after_reductions(person, period):
    """Income tax without the Step 7 charges, which are not tax on income."""
    return max_(
        0,
        person("income_tax_pre_charges", period)
        - person("income_tax_reductions", period),
    )


def _tax_on_other_counted_income(
    person, period, parameters, use_report, counted_income_changes
):
    """Tax on counted income other than pay, for people with a report.

    The report gives the tax deducted from the pay. HB Regs 2006 Sch 5 para 1,
    HB (SPC) Regs 2006 reg 33(12) and IS Regs 1987 Sch 9 para 1 also disregard
    the tax on other income the test takes into account. No provision says how
    to split one person's tax between the two. The model gives the other income
    the rest of the tax due on both, but no less than its tax without the pay
    and no more than the tax it adds on top of the pay. So where a pension has
    the personal allowance and the employer deducts tax from every pound of
    pay, no tax is deducted twice. The tests count no ordinary rent from
    property, interest or dividends, so this leaves their tax out.
    """
    p = parameters(period).gov
    basic_income = p.contrib.ubi_center.basic_income.interactions
    taxable = {
        name: person(name, period)
        for name in p.hmrc.income_tax.adjusted_net_income_components
        if name != "taxable_employment_income"
    }
    if basic_income.include_in_taxable_income:
        taxable["basic_income"] = person("basic_income", period)
    counted = {
        name: taxable[name] for name in COUNTED_TAXABLE_INCOME if name in taxable
    }
    # The tests leave out miscellaneous receipts matched to Part 2 capital. The
    # trading allowance then comes off the receipts that are left.
    counted["taxable_miscellaneous_income"] = person(
        "legacy_benefits_miscellaneous_income", period
    ) - person("miscellaneous_income_trading_allowance_deduction", period)
    # Rent for letting part of the home is counted; other rent is not.
    counted["taxable_property_income"] = person("taxable_rent_a_room_income", period)
    if basic_income.include_in_means_tests and "basic_income" in taxable:
        counted["basic_income"] = taxable["basic_income"]
    changes = {} if counted_income_changes is None else counted_income_changes()
    counted = {
        name: np.clip(counted.get(name, 0) + changes.get(name, 0), 0, max_(amount, 0))
        for name, amount in taxable.items()
    }
    has_other_income = use_report & np.logical_or.reduce(
        [amount > 0 for amount in counted.values()]
    )
    if not has_other_income.any():
        return person.empty_array()

    # All the tax the employer took, even where the pay left after National
    # Insurance and pension contributions limits the deduction from earnings.
    reported = person("employment_income_tax_paid", period)
    pay = person("taxable_employment_income", period)
    letting = person("taxable_rent_a_room_income", period)
    relieved = person("property_finance_costs_relieved", period)
    # Housing Benefit works out the relief that goes with the rent it counts.
    counted_relieved = changes.get("property_finance_costs_relieved", relieved)
    pension_relief = person("pension_contributions_relief", period)
    payroll_relief = person("net_pay_pension_relief", period)
    election = person("makes_marriage_allowance_election", period)

    def tax_with_same_election(branch_person, period):
        # A couple makes one Marriage Allowance election for the year. Do not
        # let them choose again because the branch leaves some income out.
        set_model_value(
            branch_person.simulation,
            "makes_marriage_allowance_election",
            period,
            election,
        )
        return _income_tax_after_reductions(branch_person, period)

    def tax(people, other_income, with_pay=True):
        # These people's tax on their pay and this other income, on a branch.
        # Everyone else keeps their own income.
        inputs = {
            name: where(people, other_income.get(name, 0), amount)
            for name, amount in taxable.items()
        }
        if not with_pay:
            inputs["taxable_employment_income"] = where(people, 0, pay)
        # An employer's deduction reflects contributions taken from the pay
        # before tax. The provider claims the relief on personal ones.
        inputs["pension_contributions_relief"] = where(
            people, payroll_relief * with_pay, pension_relief
        )
        # The reduction for finance costs comes off the tax on the let
        # property, not the tax on rent for part of the home, as in
        # legacy_means_test_tax_split.
        profits = max_(0, other_income.get("taxable_property_income", 0) - letting)
        inputs["property_finance_costs_relieved"] = where(
            people, min_(counted_relieved, profits), relieved
        )
        return calculated_tax(person, period, inputs, tax_with_same_election)

    # Take two partners with reports one at a time. Under some reforms, one
    # partner's income changes the other's tax.
    other_tax = person.empty_array()
    order = person.get_rank(
        person.benunit, person.empty_array(), condition=has_other_income
    )
    for position in range(int(order.max()) + 1):
        people = order == position
        tax_on_both = tax(people, counted)
        highest = max_(0, tax_on_both - tax(people, {}))
        lowest = min_(highest, tax(people, counted, with_pay=False))
        rest = max_(lowest, min_(highest, tax_on_both - reported))
        other_tax = where(people, rest, other_tax)
    return other_tax


def legacy_applicable_income_tax(
    benunit,
    period,
    parameters,
    pension_contribution_deduction_rate,
    statutory_pay_is_earnings,
    estimated_tax=None,
    counted_income_changes=None,
):
    """Claimant and partner's tax deduction for HB or Income Support.

    ``estimated_tax`` takes a mask of people and returns each benefit unit's
    estimated deduction for them. Housing Benefit passes one that adjusts the
    tax on Part 2 capital income.

    A payroll report replaces the estimated tax on its person's pay only. The
    deduction adds the tax on their other counted income
    (_tax_on_other_counted_income).
    ``counted_income_changes`` returns a scheme's changes to that income, by
    taxable income variable. Housing Benefit passes one for Part 2 capital
    income, rent from non-dependants and the Scottish Carer Supplement.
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
    # partners, so floor only their combined deduction. The floor also stops
    # one partner's negative estimate from cancelling tax withheld from the
    # other's pay.
    estimated = max_(0, estimated_tax(members & ~use_report))
    if not use_report.any():
        return estimated
    other_tax = _tax_on_other_counted_income(
        person, period, parameters, use_report, counted_income_changes
    )
    return estimated + benunit.sum(where(use_report, reported + other_tax, 0))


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
    tax definition of total_income and its component list. Payments from
    discretionary trusts, which these tests disregard, and the tax on them
    are in neither (trust_payment_tax). Benefits in kind
    are not earnings (reg 35(2)(a)), but PAYE collects the tax on them from
    the employment's pay, so they count with earnings in that share and in
    the base, though not in the earnings themselves. Housing Benefit
    (housing_benefit_net_earnings), Council Tax Reduction
    (council_tax_reduction_net_earnings) and Income Support
    (income_support_net_earnings) use these deductions. In Great Britain,
    HB and IS use a qualifying payroll report (_legacy_payroll_report) for
    the person's pay, here and in applicable income. Other taxable income
    does not rule a report out, unless it is from self-employment.
    Applicable income adds the tax on other counted income.
    Council Tax Reduction uses the estimate in this helper. In Merton, Newham,
    Kingston upon Thames and Westminster, the working-age schemes use a
    qualifying report outside this helper (london_payroll_report). In Wales and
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
    # payment and is not deducted from earnings. These tests disregard
    # payments from discretionary trusts, so neither the payments nor the tax
    # on them are shared here.
    tax = person("income_tax_before_winter_fuel_payment_charge", period)
    tax = tax - min_(trust_payment_tax(person, period), max_(0, tax))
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
