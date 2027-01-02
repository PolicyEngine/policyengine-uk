from functools import wraps

from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.income_tax import (
    dividend_tax_credit_on_taxed_dividends,
    first_extended_scottish_threshold,
    personal_reliefs_for_income_tax,
    supplied_tax_input,
    uk_or_scottish_basic_rate,
    uses_scottish_income_tax,
)
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    tax_on_counted_income_from_withdrawn_allowance,
)
from policyengine_uk.utils.part_2_tax import calculated_tax
from policyengine_uk.utils.pensions import pension_contributions_relief_amount
from policyengine_uk.utils.supplied_inputs import set_model_value, stored_as_input
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    NO_EARNINGS,
    PRE_CHARGE_TAX,
    calculated_income_tax,
    earnings_sources,
    person_variable_with_inputs,
)
from policyengine_uk.variables.household.demographic.country import Country

HB_STATUTORY_PAY = [
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
]

# Taxable income other than earnings that the legacy means tests count. A test
# that leaves some of it out takes that off in counted_income_changes.
# Miscellaneous income and rent for letting part of the home are added
# separately.
COUNTED_TAXABLE_INCOME = ("taxable_pension_income", "taxable_social_security_income")


def assessment_units(person, benunit):
    """Continue the calling formula on a branch with changed income.

    Simulation.calculate decodes enum values outside a formula. Keep the
    caller's calculation stack while assessing the benefit units.
    """
    person.simulation.tracer = benunit.simulation.tracer
    return person.simulation.populations["benunit"]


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
                units = assessment_units(person, benunit)
                return assessment(units, period, parameters, *args)

            return person_variable_with_inputs(
                benunit.simulation, period, {"basic_income": retained}, adjusted
            )

        return evaluate

    return decorate


def legacy_national_insurance(person, period, *, exact=False):
    """Exclude voluntary Class 3 before combining members' deductions."""
    total = person("national_insurance", period)
    class_3 = person("ni_class_3", period)
    if exact:
        total = exact_amount(total)
        class_3 = exact_amount(class_3)
    # A calculated total includes the signed component. An entered total
    # is a ceiling, so a negative entry must never increase it.
    if not class_3.any():
        return total
    excluded = (
        max_(0, class_3)
        if stored_as_input(person, "national_insurance", period)
        else class_3
    )
    return where(class_3 == 0, total, max_(0, total - excluded))


def _legacy_payroll_report(
    person,
    period,
    parameters,
    statutory_pay_is_earnings,
    pension_contribution_deduction_rate,
    *,
    hb_earnings_limit=False,
):
    """Return each report and whether it replaces the estimated tax on pay.

    Other taxable income does not decide this: the report still gives the
    tax deducted from the pay (HB Regs 2006 reg 36(3)(a)).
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
    eligible = in_great_britain & (person("self_employment_income", period) == 0)
    if hb_earnings_limit:
        # SI 2006/214 reg 36(2)(a) and SR 2006/406 reg 34(2)(a).
        # The wage limits the disregard independently of the overall tax
        # deduction in applicable income, even alongside a trade.
        eligible |= person.benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
    can_use_report = has_earnings & eligible & valid_report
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
    remaining = max_(0, earnings - class_1 - pension)
    return min_(reported, remaining), can_use_report


def payroll_tax_for_earnings(
    person,
    period,
    parameters,
    statutory_pay_is_earnings,
    pension_contribution_deduction_rate,
):
    """Tax that net earnings take off a person's pay and trade, where it was
    reported, and whether it was."""
    reported, use_report = _legacy_payroll_report(
        person,
        period,
        parameters,
        statutory_pay_is_earnings,
        pension_contribution_deduction_rate,
        hb_earnings_limit=statutory_pay_is_earnings,
    )
    profit = person("self_employment_income", period)
    beside_profit = use_report & (profit > 0)
    if statutory_pay_is_earnings and beside_profit.any():
        # Pension-age HB regs 39(2)(b) and 40. Only the profit above
        # personal reliefs bears notional tax, independently of PAYE.
        hmrc = parameters(period).gov.hmrc.income_tax
        rate = uk_or_scottish_basic_rate(person, period, hmrc.rates)
        reliefs = personal_reliefs_for_income_tax(
            person, period, include_marriage_allowance=True
        )
        reduction = person("married_couples_allowance_deduction", period)
        if period.start.year < 2016:
            # Until 5 April 2016 reg 40(1) allowed the ordinary personal
            # relief alone (SI 2016/233 reg 5(5)).
            reliefs = min_(reliefs, hmrc.allowances.personal_allowance.amount)
            reduction = 0
        trade_tax = max_(0, rate * max_(0, profit - reliefs) - reduction)
        reported = reported + where(beside_profit, trade_tax, 0)
    return reported, use_report


def payroll_tax_for_comparison(
    person, period, parameters, pension_contribution_deduction_rate
):
    """Reports used for net earnings but absent from the ordinary deduction."""
    tax, use_report = payroll_tax_for_earnings(
        person, period, parameters, True, pension_contribution_deduction_rate
    )
    if use_report.any():
        _, in_deduction = _legacy_payroll_report(
            person, period, parameters, True, pension_contribution_deduction_rate
        )
        use_report = use_report & ~in_deduction
    return tax, use_report


def payroll_tax_beyond_the_estimate(person, period, parameters, tax, use_report):
    """Pension-age tax taken from earnings above what the model says they add.

    Net earnings use the report in Northern Ireland and beside a trade, while
    the deduction from counted income keeps the estimate there. Without this
    the difference would count as income (SI 2006/214 regs 33(12), 36(2)(a))."""
    if not use_report.any():
        return np.zeros(person.count)
    without_earnings = supplied_tax_input(person, NO_EARNINGS, period)
    if without_earnings is None:
        # The couple doesn't choose again about the Marriage Allowance: an
        # election that only the missing pay brings is tax that nobody owes.
        # The employer may take only part of a company car's tax from pay.
        # Reg 35(2)(a) leaves the car out of both sides of the estimate.
        pay = [*earnings_sources(parameters, period, NO_EARNINGS), "benefits_in_kind"]
        election = "makes_marriage_allowance_election"
        without_earnings = calculated_income_tax(
            person,
            period,
            {
                **dict.fromkeys(pay, np.zeros(person.count)),
                election: person(election, period),
            },
        )
    estimate = max_(0, person(PRE_CHARGE_TAX, period) - without_earnings)
    return where(use_report, max_(0, tax - estimate), 0)


def _income_tax_after_reductions(person, period):
    """Income tax without the Step 7 charges, which are not tax on income."""
    # SI 2006/214 reg 33(12) disregards only the tax payable. Recompute
    # the credit on each branch as the pay can change which dividends are taxed.
    return max_(
        0,
        person("income_tax_pre_charges", period)
        - person("income_tax_reductions", period)
        - dividend_tax_credit_on_taxed_dividends(person, period),
    )


def _relieved_pension_contributions(person, period, parameters, with_pay):
    """Contributions relieved with or without the person's pay: first those
    taken from pay before tax, then those relieved at source.

    FA 2004 s. 190 limits the relief to relevant UK earnings, here the pay: a
    trade's profit is not part of this sum. Without the pay, only relief at
    source is left, up to the basic amount (s. 191(7)).
    """
    hmrc = parameters(period).gov.hmrc
    earnings = person("taxable_employment_income", period) * with_pay
    age = person("age", period)

    def relief(contributions, at_source):
        amount = person(contributions, period)
        return max_(
            0,
            pension_contributions_relief_amount(amount, earnings, at_source, age, hmrc),
        )

    relieved = relief(
        "pension_contributions", person("personal_pension_contributions", period)
    )
    supplied = supplied_tax_input(person, "pension_contributions_relief", period)
    if supplied is not None:
        relieved = min_(relieved, supplied)
    from_pay = min_(relieved, relief("employee_pension_contributions", 0))
    return from_pay, relieved - from_pay


def _pays_above_basic_rate(person, period, parameters, gross_gift):
    """Whether relief at source raises the person's rate limits.

    FA 2004 s. 192(4) and (4B) raise the basic and higher rate limits only for
    someone charged at the higher or additional rate, and s. 192(4A) raises the
    Scottish limits only for someone charged above the Scottish basic rate.
    Before 2017-18 a Scottish taxpayer had the UK limits and s. 192(4).
    Dividends, savings from 2017-18 and, outside Scotland, property income from
    2027-28 have rates of their own, which do not count.
    """
    rates = parameters(period).gov.hmrc.income_tax.rates
    non_savings = person("non_savings_income_after_allowances", period)
    at_main_rates = non_savings
    if period.start.year >= 2027:
        at_main_rates = non_savings - person(
            "taxable_property_income_after_allowances", period
        )
    above = at_main_rates > rates.uk.thresholds[1] + gross_gift
    if period.start.year < 2017:
        savings = ["higher_rate_savings_income", "add_rate_savings_income"]
        above |= add(person, period, savings) > 0
    scale = rates.scotland.rates
    limit = scale.thresholds[first_extended_scottish_threshold(scale)]
    return where(
        uses_scottish_income_tax(person, period),
        non_savings > limit + gross_gift,
        above,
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
    pay, no tax is deducted twice.

    Income Support and working-age Housing Benefit count no interest, dividends
    or ordinary rent, only rent for letting part of the home, so this leaves the
    tax on the rest out. Pension-age Housing Benefit counts interest, dividends
    and rent matched to Part 2 capital of more than £10,000, and
    ``counted_income_changes`` adds those with their tax.

    Each amount of tax is worked out again on the income it covers: the
    allowances and their taper, the rate limits, the relief on pension
    contributions, the reduction for finance costs with its limits, and the
    other reductions. The Marriage Allowance election stays as it is. So does
    the choice about the property allowance, except for someone whose Part 2
    rent is counted: it then goes with that rent. Step 7 charges are left out.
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
    if "taxable_social_security_income" in counted:
        # Neither test counts the Scottish carers' two supplements.
        counted["taxable_social_security_income"] = counted[
            "taxable_social_security_income"
        ] - add(person, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS))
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
    let_profits = max_(0, taxable["taxable_property_income"] - letting)
    payroll_giving = person("payroll_giving", period)
    pension_relief = person("pension_contributions_relief", period)
    relieved_contributions = {
        with_pay: _relieved_pension_contributions(person, period, parameters, with_pay)
        for with_pay in (True, False)
    }
    gross_gift = person("gift_aid_grossed_up", period)
    supplied_relief = supplied_tax_input(
        person, "property_finance_costs_relieved", period
    )
    finance_costs = (
        person("property_finance_costs_relievable", period)
        if supplied_relief is None
        else supplied_relief
    )
    uses_property_allowance = person("uses_property_allowance", period)
    # Housing Benefit works out the choice that goes with the rent it counts.
    counted_rent_uses_allowance = changes.get(
        "uses_property_allowance", uses_property_allowance
    )
    election = person("makes_marriage_allowance_election", period)

    def tax(people, other_income, with_pay=True):
        # These people's tax on their pay and this other income, on a branch.
        # Everyone else keeps their own income.
        inputs = {
            name: where(people, other_income.get(name, 0), amount)
            for name, amount in taxable.items()
        }
        if not with_pay:
            inputs["taxable_employment_income"] = where(people, 0, pay)
            inputs["payroll_giving"] = where(people, 0, payroll_giving)
        # Only contributions taken from pay before tax come off the income. For
        # personal ones the provider claims basic rate tax, and the taxpayer
        # gets the rest through higher rate limits (FA 2004 s. 192(3) and (4)).
        from_pay, at_source = relieved_contributions[with_pay]
        at_source = where(people, at_source, 0)
        inputs["pension_contributions_relief"] = where(people, from_pay, pension_relief)
        # The costs come off the let property's profit first. Only costs above
        # all of that profit lower the tax on rent for part of the home. The
        # income tax formula limits the total to the profits included here and
        # to the income above the allowances (ITTOIA 2005 s. 274AA(2), (3)).
        profits = max_(0, other_income.get("taxable_property_income", 0) - letting)
        above_profits = max_(0, finance_costs - max_(let_profits, profits))
        relievable = min_(finance_costs, profits) + min_(above_profits, letting)
        inputs["property_finance_costs_relievable"] = where(
            people,
            where(counted_rent_uses_allowance, 0, relievable),
            finance_costs,
        )

        def tax_and_raised_limits(branch_person, period):
            # A couple makes one Marriage Allowance election for the year, and
            # a landlord one choice about the property allowance. Do not let
            # them choose again because the branch leaves some income out. The
            # taxable rent above already has any property allowance taken off.
            branch = branch_person.simulation
            for name, choice in {
                "makes_marriage_allowance_election": election,
                "uses_property_allowance": uses_property_allowance & ~people,
            }.items():
                set_model_value(branch, name, period, choice)
            if supplied_relief is not None:
                branch.delete_arrays("property_finance_costs_relieved", period)
            due = _income_tax_after_reductions(branch_person, period)
            raised = at_source > 0
            if raised.any():
                raised &= _pays_above_basic_rate(
                    branch_person, period, parameters, gross_gift
                )
            incomes = {
                name: branch_person(name, period)
                for name in ("net_income", "adjusted_net_income")
            }
            return due, raised, incomes

        due, raised, incomes = calculated_tax(
            person, period, inputs, tax_and_raised_limits
        )
        if (at_source > 0).any():
            # A contribution relieved at source comes off adjusted net income
            # (ITA 2007 s. 58 Step 3), whether or not it raises a limit: FA 2004
            # s. 192(4) asks what is taxed "apart from this section", so before
            # that. Where it does raise them, it does so as a Gift Aid gift does.
            # Hold net income too, which would follow the lower figure.
            inputs["net_income"] = incomes["net_income"]
            inputs["adjusted_net_income"] = incomes["adjusted_net_income"] - at_source
            inputs["gift_aid_grossed_up"] = gross_gift + at_source * raised
            due, _, _ = calculated_tax(person, period, inputs, tax_and_raised_limits)
        return due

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


def estimate_beside_a_report(person, period, parameters, members, use_report):
    """What to add to a partner's estimated tax where the other has a report.

    legacy_means_test_deducted_income_tax counts the Child Benefit charge that
    a couple's earnings add. Where the pay of one partner moves the charge off
    the other, the first estimate rises and the second falls. A payroll report
    replaces the first and holds no charge, so on its own the second would take
    the charge off tax that partner does pay. This keeps the charge in the
    remaining estimate between nothing and what the couple's earnings add.
    """
    charge = person("CB_HITC", period)
    partner = (
        members
        & ~use_report
        & person.benunit.any(use_report)
        & (person.benunit.sum(charge * members) > 0)
    )
    charges = parameters(period).gov.hmrc.income_tax.step_7_additional_tax
    supplied = any(
        supplied_tax_input(person, name, period) is not None
        for name in (
            "legacy_means_test_deducted_income_tax",
            "legacy_means_test_uncounted_income_tax_without_earnings",
        )
    )
    if not partner.any() or "CB_HITC" not in charges or supplied:
        return person.empty_array()
    sources = earnings_sources(parameters, period, NO_EARNINGS)
    without_earnings = person_variable_with_inputs(
        person.simulation,
        period,
        dict.fromkeys(sources, np.zeros(person.count)),
        "CB_HITC",
        recalculate=(PRE_CHARGE_TAX, "legacy_means_test_income_tax"),
    )
    added = (charge - without_earnings) * members
    couple = person.benunit.sum(added)
    kept = max_(0, min_(added, couple))
    return ((kept - added) * partner).astype(charge.dtype)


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

    ``estimated_tax`` takes a mask of people and an amount to add to each
    person's estimate, and returns each benefit unit's estimated deduction for
    them. Housing Benefit passes one that adjusts the tax on Part 2 capital
    income.

    A payroll report replaces the estimated tax on its person's pay only. The
    deduction adds the tax on their other counted income
    (_tax_on_other_counted_income), and the tax that a Gift Aid shortfall brings
    back on counted income, as far as the payroll hasn't taken it.
    ``counted_income_changes`` returns a scheme's changes to that income, by
    taxable income variable. Housing Benefit passes one for Part 2 capital
    income and rent from non-dependants.
    """
    person = benunit.members
    members = person("is_claimant_or_partner", period)
    if estimated_tax is None:
        estimate = person("legacy_means_test_deducted_income_tax", period)

        def estimated_tax(people, adjustment=0):
            return benunit.sum((estimate + adjustment) * people)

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
    if not use_report.any():
        return max_(0, estimated_tax(members))
    adjustment = estimate_beside_a_report(
        person, period, parameters, members, use_report
    )
    estimated = max_(0, estimated_tax(members & ~use_report, adjustment))
    other_tax = _tax_on_other_counted_income(
        person, period, parameters, use_report, counted_income_changes
    )
    withdrawn = tax_on_counted_income_from_withdrawn_allowance(
        person, period, parameters
    )
    payroll = person("employment_income_tax_paid", period)
    due = _income_tax_after_reductions(person, period) + withdrawn
    other_tax = other_tax + min_(withdrawn, max_(0, due - payroll - other_tax))
    return estimated + benunit.sum(where(use_report, reported + other_tax, 0))


def person_net_earnings(
    person,
    period,
    pension_contribution_deduction_rate,
    statutory_pay_is_earnings=True,
    *,
    include_taxable_basic_income=False,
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
    before the Winter Fuel Payment charge. The two supplements for carers in
    Scotland, which no test counts, and the tax they add are left out of both.
    This is independent of the income tax definition of total_income and its
    component list. Benefits in kind
    are not earnings (reg 35(2)(a)), but PAYE collects the tax on them from
    the employment's pay, so they count with earnings in that share and in
    the base, though not in the earnings themselves. Housing Benefit
    (housing_benefit_net_earnings), Council Tax Reduction
    (council_tax_reduction_net_earnings) and Income Support
    (income_support_net_earnings) use these deductions. In Great Britain,
    HB and IS use a qualifying payroll report (_legacy_payroll_report) for
    the person's pay, here and in applicable income. Other taxable income
    does not rule a report out, unless it is from self-employment.
    For the pension-age HB earnings limit alone, a report also applies
    in Northern Ireland and alongside separately assessed trade profits.
    Applicable income adds the tax on other counted income.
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
    # In HB and CTR, taxable basic income bears its share of tax without
    # becoming earnings. Excluded payments have already been removed.
    if include_taxable_basic_income:
        income_before_losses += max_(person("basic_income", period), 0)
    # Benefits in kind are taxed with the pay but are not earnings.
    benefits_in_kind = person("benefits_in_kind", period)
    taxed_with_earnings = earnings + benefits_in_kind
    # Leave out the two supplements that no test counts.
    uncounted = add(person, period, list(TAXED_BUT_NOT_COUNTED_BENEFITS))
    income_before_losses = max_(income_before_losses + benefits_in_kind - uncounted, 0)
    earnings_share = np.divide(
        taxed_with_earnings,
        income_before_losses,
        out=np.zeros_like(taxed_with_earnings),
        where=income_before_losses > 0,
    )
    # Tax before the winter fuel payment charge: the charge recovers a
    # payment and is not deducted from earnings.
    tax = person("income_tax_before_winter_fuel_payment_charge", period)
    household = person.household
    supplement_beside_pay = household.any(uncounted != 0) & household.any(
        taxed_with_earnings > 0
    )
    if supplement_beside_pay.any():
        # And the tax they add. Supplied tax keeps its amount, less that.
        added = person("legacy_means_test_uncounted_benefit_income_tax", period)
        tax = where(supplement_beside_pay, max_(0, tax - added), tax)
    income_tax = tax * min_(earnings_share, 1)
    if use_reported_employment_tax:
        reported, use_report = payroll_tax_for_earnings(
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
