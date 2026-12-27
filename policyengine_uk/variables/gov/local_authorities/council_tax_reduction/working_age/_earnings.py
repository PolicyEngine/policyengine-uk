from policyengine_uk.model_api import *
from policyengine_uk.utils.class_2 import class_2_liable
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_income_tax import (
    earnings_tax_reductions,
    uc_payroll_report,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    _legacy_payroll_report,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_wales_scheme,
    is_westminster_working_age,
)

STATUTORY_PAY = [
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
]

# Taxable income in earned_income_tax's base, other than earnings, that the
# working-age schemes do not count as unearned income. Property income is
# outside that base (property_income_tax), as are savings and dividends.
NOT_COUNTED_TAXABLE_UNEARNED = ["scottish_carer_supplement"]


def london_disregard_schemes(benunit, period, parameters):
    """The same Schedule 7 must govern the earnings cap and the disregard."""
    p = parameters(period).gov.local_authorities
    merton, newham, kingston = (
        council.council_tax_reduction.working_age.earnings_disregard
        for council in (p.merton, p.newham, p.kingston_upon_thames)
    )
    area = benunit.household("local_authority", period)
    country = benunit.household("country", period)
    pensioner = benunit("council_tax_reduction_pensioner", period)
    masks = (
        is_merton_working_age(area, country, pensioner) & merton.in_effect,
        is_newham_working_age(area, country, pensioner) & newham.in_effect,
        is_kingston_upon_thames_working_age(area, country, pensioner)
        & kingston.in_effect,
    )
    return masks, (merton, newham, kingston)


def london_trade_deductions(person, period):
    """Paragraph 62's notional tax and contributions on a trade's profit.

    Merton, Newham and Kingston allow the reliefs of ITA 2007 Part 3 Chapters
    2, 3 and 3A. The default scheme, which Westminster mirrors, allows only the
    personal allowance, as Scotland does.
    """
    westminster = is_westminster_working_age(
        person.household("local_authority", period),
        person.household("country", period),
        person.benunit("council_tax_reduction_pensioner", period),
    )
    return where(
        westminster,
        person("council_tax_reduction_scotland_self_employment_deductions", period),
        person("pension_credit_self_employment_deductions", period),
    )


def exempt_work_candidate(person, period):
    """Applicant or partner subject to the Schedule 7 paragraph 12 test."""
    qualifies = (
        add(person, period, ["esa_contrib", "incapacity_benefit", "sda"]) > 0
    ) | person("receives_limited_capability_for_work_credits", period)
    return person("is_council_tax_reduction_applicant_or_partner", period) & qualifies


def london_payroll_report(person, period, parameters):
    """Tax deducted from pay under paragraph 52(3)(a), and who has a report.

    A report qualifies as in Housing Benefit, whose reg 36(3)(a) has the same
    words. A trade does not rule it out here: paragraph 62 charges the profit
    its own notional tax, so the tax on pay stays separate. Half of workplace
    pension contributions come off the pay (paragraph 52(3)(b)). Half of
    personal ones come off the profit left after that tax first (paragraph
    61(3)(c)), and off the pay only where the profit cannot cover them.
    """
    profit = max_(0, person("self_employment_income", period))
    reported, use_report = _legacy_payroll_report(
        person,
        period,
        parameters,
        statutory_pay_is_earnings=True,
        pension_contribution_deduction_rate=person.benunit(
            "council_tax_reduction_pension_contribution_deduction_rate", period
        ),
        trade_profit=max_(0, profit - london_trade_deductions(person, period)),
    )
    if use_report.any():
        use_report = use_report & ~_keep_estimated_tax(person, period, parameters)
    return reported, use_report


def _payroll_lcwra(person, period, parameters):
    """Restore the usual disability default on rows omitted from a situation."""
    name = "uc_limited_capability_for_WRA"
    assessed = person(name, period)
    original = getattr(person.get_holder(name), "_assessment_inputs", {}).get(period)
    if original is None or not np.shares_memory(original, assessed):
        return assessed
    if not is_supplied_input(person, name, period, assessed):
        return assessed
    supplied = split_amount_rows(person, name, period, assessed)
    if supplied.all():
        return assessed
    variable = person.simulation.tax_benefit_system.get_variable(name)
    formula = variable.get_formula(period)
    if formula is None:
        return assessed
    return assessed | (~supplied & formula(person, period, parameters))


def _keep_estimated_tax(person, period, parameters):
    """Keep both partners on the estimate where the scheme is incomplete."""
    family = person.benunit
    area = person.household("local_authority", period)
    country = person.household("country", period)
    pensioner = family("council_tax_reduction_pensioner", period)
    member = person("is_council_tax_reduction_applicant_or_partner", period)

    # Westminster's Schedule 7 earnings disregards are missing.
    keep = is_westminster_working_age(area, country, pensioner)
    # Paragraph 57(1)(c): the income assessment omits childcare charges.
    keep = keep | family.any(person("childcare_expenses", period) > 0)
    # Schedule 3: ESA components are missing and credits alone cannot settle them.
    unresolved = (person("esa_contrib", period) > 0) | person(
        "receives_limited_capability_for_work_credits", period
    )
    # Schedule 3 paragraph 12: assessment alone can give the enhanced premium.
    unresolved = unresolved | _payroll_lcwra(person, period, parameters)
    # Kingston also awards the enhanced premium for either daily living rate.
    kingston = is_kingston_upon_thames_working_age(area, country, pensioner)
    unresolved = unresolved | (kingston & (person("pip_dl", period) > 0))
    # Schedule 3 paragraph 10: a benefit in payment or blindness gives the
    # ordinary disability premium; the model reads only the indicator.
    benefits = [
        "attendance_allowance",
        "dla",
        "pip",
        "armed_forces_independence_payment",
        "sda",
        "incapacity_benefit",
    ]
    counted = (
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )
    unresolved = unresolved | (
        ((add(person, period, benefits) > 0) | person("is_blind", period)) & ~counted
    )
    keep = keep | family.any(member & unresolved)

    # ESA regs 45(4) and 95(2)(b): annual payroll cannot separate leave weeks.
    leave = np.logical_or.reduce([person(name, period) > 0 for name in STATUTORY_PAY])
    if leave.any():
        schemes, _ = london_disregard_schemes(family, period, parameters)
        keep = keep | (
            np.logical_or.reduce(schemes)
            & family.any(leave & exempt_work_candidate(person, period))
        )
    return keep


def _self_employed_net_profit(person, period, parameters, london):
    """Net profit of a self-employed earner without Universal Credit, before
    the pension deduction. London paragraph 62 allows the same personal
    reliefs and contributions as Pension Credit. The devolved schemes use
    the calculation below.

    The profit less an amount for income tax and contributions that the
    schemes prescribe, not the tax actually paid (SSI 2012/303 regs 37(3)(b)
    and 38, applied by SSI 2021/249 reg 51(9); WSI 2013/3029 Sch 6 paras 24(3)
    and 25):
    - income tax at the basic rate on the profit less the personal allowance,
      as if the profit were the only income (Wales also allows the blind
      person's allowance; the marriage and married couple's allowances are not
      modelled);
    - Class 4 at the main rate on the profit between the profits limits;
    - until 5 April 2024, Class 2 at the weekly rate where it was payable.
    A trading loss counts as nil, and is not set against other earnings
    (SSI 2012/303 reg 37(10)).
    """
    p = parameters(period).gov.hmrc
    income_tax = p.income_tax
    class_4 = p.national_insurance.class_4
    class_2 = p.national_insurance.class_2
    profit = max_(0, person("self_employment_income", period))
    wales = is_wales_scheme(person.household("country", period))
    allowances = income_tax.allowances.personal_allowance.amount + where(
        wales, person("blind_persons_allowance", period), 0
    )
    # The basic rate is the first band of the rest-of-UK scale (ITA 2007
    # s. 6(2)) and the second of the Scottish scale, after the starter rate,
    # as in carers_allowance_earnings.
    scottish_scale = person.simulation.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates
    basic_rate = where(
        person("pays_scottish_income_tax", period),
        scottish_scale.brackets[1].rate(period.start),
        income_tax.rates.uk.rates[0],
    )
    notional_tax = basic_rate * max_(0, profit - allowances)
    notional_class_4 = (
        person("ni_class_4_liable", period)
        * class_4.contribution_scale.components[1].rate
        * max_(
            0,
            min_(profit, class_4.contribution_scale.components[2].threshold)
            - class_4.contribution_scale.components[1].threshold,
        )
    )
    # Omitted from 6 April 2024 (SI 2024/377); the flat rate is nil from
    # 2024-25.
    notional_class_2 = (
        person("ni_class_2_weeks", period)
        * class_2_liable(profit, class_2)
        * class_2.flat_rate
    )
    # ITA 2007 Part 3 Chapters 2, 3 and 3A, including the blind person's
    # allowance and marriage reliefs, as in pension-age CTR.
    net = where(
        london,
        profit - person("pension_credit_self_employment_deductions", period),
        profit - notional_tax - notional_class_4 - notional_class_2,
    )
    return max_(0, net)


def _pay_and_miscellaneous_tax(person, period):
    """Income tax and primary Class 1 on pay, and income tax on
    miscellaneous income.

    The Universal Credit split of a person's income tax
    (uc_income_tax_on_earnings, less the part on any trade) covers pay,
    statutory sick, maternity and paternity pay and Part 5 miscellaneous
    income together. The schemes count miscellaneous income as unearned
    income (SSI 2021/249 reg 57(1)(o); WSI 2013/3029 Sch 6 para 17), so that
    tax is shared between pay and miscellaneous income pro rata. Primary
    Class 1 falls on pay only and comes off it in full.
    Returns (tax on pay, Class 1 on pay, tax on miscellaneous income).
    """
    pay = person("employment_income", period) + add(person, period, STATUTORY_PAY)
    miscellaneous = max_(0, person("taxable_miscellaneous_income", period))
    income_tax = person("uc_income_tax_on_earnings", period) - person(
        "uc_income_tax_on_trade", period
    )
    class_1 = person("uc_national_insurance_on_earnings", period) - person(
        "uc_national_insurance_on_trade", period
    )
    miscellaneous_share = np.divide(
        miscellaneous,
        pay + miscellaneous,
        out=np.zeros_like(pay, dtype=float),
        where=(pay + miscellaneous) > 0,
    )
    miscellaneous_tax = income_tax * miscellaneous_share
    return income_tax - miscellaneous_tax, class_1, miscellaneous_tax


def working_age_earnings(person, period, parameters):
    """Net earnings and the employed part of them, per person.

    With an award of Universal Credit:
    - Wales uses the Secretary of State's figure for the award, which is the
      model's Universal Credit earned income before the work allowance, after
      the minimum income floor (WSI 2013/3029 Sch 6 para 9);
    - Scotland calculates earnings on the Universal Credit basis (SSI 2021/249
      regs 49 and 51(2)): employed earnings including statutory sick,
      maternity and paternity pay, and self-employed profit, less the income
      tax and National Insurance paid in respect of them and relievable
      pension contributions, with no minimum income floor. Miscellaneous
      income, which the Universal Credit model counts as earnings before the
      trading allowance, is unearned income here (reg 57(1)(o)), so all of it
      comes out, net of any tax Universal Credit deducted on it.
    Without Universal Credit:
    - employed earnings are pay and statutory sick, maternity and paternity
      pay, less the income tax and primary Class 1 contributions in respect of
      the employment (SSI 2021/249 reg 50(3)(a); WSI 2013/3029 Sch 6 para
      15(3)(a)). Scotland and Wales use the Universal Credit tax on earnings
      less the tax on any trade, shared pro rata with miscellaneous income
      (_pay_and_miscellaneous_tax). For paragraph 52(3) in Merton, Newham
      and Kingston the model uses the reported PAYE deduction where one
      qualifies (london_payroll_report). Otherwise it uses the extra tax the
      pay adds to the person's income tax. The income assessment does the
      same.
    - self-employed earnings are the net profit with the prescribed notional
      tax and contributions (_self_employed_net_profit);
    - one half of pension contributions comes off
      (council_tax_reduction_pension_contribution_deduction_rate).
    Voluntary Class 3 contributions never come off.
    Returns (net earnings, net employed earnings).
    """
    has_universal_credit = person.benunit(
        "council_tax_reduction_working_age_has_universal_credit", period
    )
    wales = is_wales_scheme(person.household("country", period))
    wales_universal_credit = person("uc_individual_earned_income", period)
    pay_tax, class_1, miscellaneous_tax = _pay_and_miscellaneous_tax(person, period)
    miscellaneous = person("miscellaneous_income_before_trading_allowance", period)
    # A qualifying payroll report replaces the whole non-trade estimate.
    # UC then deducted tax on pay alone, even if a reform excluded other income.
    _, use_report = uc_payroll_report(person, period, parameters)
    miscellaneous_tax = where(use_report, 0, miscellaneous_tax)
    scotland_universal_credit = max_(
        0,
        person("uc_individual_earned_income_before_mif", period)
        - (miscellaneous - miscellaneous_tax),
    )

    pay = person("employment_income", period) + add(person, period, STATUTORY_PAY)
    masks, _ = london_disregard_schemes(person.benunit, period, parameters)
    london = np.logical_or.reduce(masks)
    # Paragraph 52(3)(a) takes off the tax deducted from the pay. Without a
    # report, the legacy means test attributes to pay the tax that would
    # fall away without it. Leave tax on other income in place.
    if london.any():
        extra_tax = person(PRE_CHARGE_TAX, period) - person(
            "pension_credit_income_tax_without_employment_income", period
        )
        reported, london_report = london_payroll_report(person, period, parameters)
        pay_tax = where(
            london, where(london_report, reported, max_(0, extra_tax)), pay_tax
        )
        class_1 = where(london, person("ni_class_1_employee", period), class_1)
    employed = max_(0, pay - pay_tax - class_1)
    self_employed = _self_employed_net_profit(person, period, parameters, london)
    pension_rate = person.benunit(
        "council_tax_reduction_pension_contribution_deduction_rate", period
    )
    pension = pension_rate * person("pension_contributions", period)
    legacy = max_(0, employed + self_employed - pension)
    legacy_employed = np.divide(
        legacy * employed,
        employed + self_employed,
        out=np.zeros_like(legacy, dtype=float),
        where=(employed + self_employed) > 0,
    )

    universal_credit = where(wales, wales_universal_credit, scotland_universal_credit)
    # The £17.10 additional disregard, the only reader of the employed part,
    # does not apply with Universal Credit.
    net = where(has_universal_credit, universal_credit, legacy)
    net_employed = where(has_universal_credit, 0, legacy_employed)
    return net, net_employed


def working_age_unearned_income_tax(person, period, parameters):
    """Income tax on the person's counted taxable unearned income.

    earned_income_tax is the tax on non-savings income other than property
    income, before the Step 6 tax reductions: earnings, pensions and taxable
    social security benefits. uc_income_tax_on_earnings (earnings being the
    lowest slice) bears those reductions first, so the formula takes them off
    earned_income_tax too. Less the tax on earnings, the rest is tax on
    pensions and benefits, shared pro rata with the taxable ones the schemes
    do not count (the Scottish Carer Supplement). The tax on miscellaneous
    income, which the schemes count as unearned income, is added
    (_pay_and_miscellaneous_tax).
    """
    other_non_savings_tax = max_(
        0,
        person("earned_income_tax", period)
        - earnings_tax_reductions(person, period, parameters)
        - person("uc_income_tax_on_earnings", period),
    )
    base = add(
        person, period, ["taxable_pension_income", "taxable_social_security_income"]
    )
    not_counted = add(person, period, NOT_COUNTED_TAXABLE_UNEARNED)
    counted_share = np.divide(
        max_(0, base - not_counted),
        base,
        out=np.ones_like(base, dtype=float),
        where=base > 0,
    )
    _, _, miscellaneous_tax = _pay_and_miscellaneous_tax(person, period)
    return other_non_savings_tax * counted_share + miscellaneous_tax
