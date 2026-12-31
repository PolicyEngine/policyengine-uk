from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_suspension import suspended_months, suspended_earnings
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    without_excluded_basic_income,
)
from policyengine_uk.utils.class_2 import class_2_liable
from policyengine_uk.utils.income_tax import uk_or_scottish_basic_rate
from policyengine_uk.utils.legacy_means_test_tax import (
    TAXED_BUT_NOT_COUNTED_BENEFITS,
    tax_on_counted_income_from_withdrawn_allowance,
)
from policyengine_uk.utils.uc_income_tax import (
    earnings_tax_reductions,
    uc_earned_miscellaneous_income,
    tax_on_trade_from_withdrawn_allowance,
    ctr_payroll_report,
    uc_taxable_earned_miscellaneous_income,
    uc_taxable_unearned_miscellaneous_income,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_wales_scheme,
)

STATUTORY_PAY = [
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
]

# Taxable income in earned_income_tax's base, other than earnings, that the
# working-age schemes do not count as unearned income. Property income is
# outside that base (property_income_tax), as are savings and dividends.
NOT_COUNTED_TAXABLE_UNEARNED = list(TAXED_BUT_NOT_COUNTED_BENEFITS)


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
        wales,
        add(
            person,
            period,
            ["blind_persons_allowance", "blind_persons_allowance_from_claim"],
        ),
        0,
    )
    basic_rate = uk_or_scottish_basic_rate(person, period, income_tax.rates)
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
    """Income tax and primary Class 1 on pay, and income tax on the
    miscellaneous income that Universal Credit counts as earnings.

    The Universal Credit split of a person's income tax
    (uc_income_tax_on_earnings, less the part on any trade) covers pay,
    statutory sick, maternity and paternity pay and the miscellaneous income
    that Universal Credit counts as earnings together. The schemes count
    miscellaneous income as unearned income (SSI 2021/249 reg 57(1)(o); WSI
    2013/3029 Sch 6 para 17), so that tax is shared between pay and that
    miscellaneous income pro rata. The split leaves out the miscellaneous
    income that Universal Credit counts as unearned
    (uc_unearned_miscellaneous_income), as it does a pension. Primary Class 1
    falls on pay only and comes off it in full.
    Returns (tax on pay, Class 1 on pay, tax on that miscellaneous income).
    """
    pay = person("employment_income", period) + add(person, period, STATUTORY_PAY)
    miscellaneous = max_(0, uc_taxable_earned_miscellaneous_income(person, period))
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


@without_excluded_basic_income(ctr=True)
def _london_pay_tax(benunit, period, parameters):
    person = benunit.members
    return person(PRE_CHARGE_TAX, period) - person(
        "pension_credit_income_tax_without_employment_income", period
    )


def _legacy_earnings(person, period, parameters):
    """Net pay, net profit and the pension contributions to take off them, per
    person, without Universal Credit (see working_age_earnings)."""
    pay_tax, class_1, _ = _pay_and_miscellaneous_tax(person, period)
    pay = person("employment_income", period) + add(person, period, STATUTORY_PAY)
    masks, _ = london_disregard_schemes(person.benunit, period, parameters)
    london = np.logical_or.reduce(masks)
    # Paragraph 52(3). The legacy means test attributes to pay the tax
    # that would fall away without it. Leave tax on other income in place.
    if london.any():
        extra_tax = _london_pay_tax(
            person.simulation.populations["benunit"], period, parameters
        )
        pay_tax = where(london, max_(0, extra_tax), pay_tax)
        class_1 = where(london, person("ni_class_1_employee", period), class_1)
    employed = max_(0, pay - pay_tax - class_1)
    self_employed = _self_employed_net_profit(person, period, parameters, london)
    pension_rate = person.benunit(
        "council_tax_reduction_pension_contribution_deduction_rate", period
    )
    pension = pension_rate * person("pension_contributions", period)
    return employed, self_employed, pension


def deductible_pension_contributions(person, period, parameters):
    """Paragraph 52(3) limits the deduction to the contributor's own earnings."""
    employed, self_employed, pension = _legacy_earnings(person, period, parameters)
    return min_(pension, employed + self_employed)


def working_age_earnings(person, period, parameters):
    """Net earnings and the employed part of them, per person.

    With an award of Universal Credit:
    - Wales uses the Secretary of State's figure for the award, which is the
      model's Universal Credit earned income before the work allowance, after
      the minimum income floor (WSI 2013/3029 Sch 6 para 9). The floor's
      extra earnings count only for the share of the year when the floor
      isn't suspended;
    - Scotland calculates earnings on the Universal Credit basis (SSI 2021/249
      regs 49 and 51(2)): employed earnings including statutory sick,
      maternity and paternity pay, and self-employed profit, less the income
      tax and National Insurance paid in respect of them and relievable
      pension contributions, with no minimum income floor. The miscellaneous
      income that the Universal Credit model counts as earnings, before the
      trading allowance, is unearned income here (reg 57(1)(o)), so all of it
      comes out, net of any tax Universal Credit deducted on it. The rest was
      never in those earnings.
    Without Universal Credit:
    - employed earnings are pay and statutory sick, maternity and paternity
      pay, less the income tax and primary Class 1 contributions in respect of
      the employment (SSI 2021/249 reg 50(3)(a); WSI 2013/3029 Sch 6 para
      15(3)(a)). Scotland and Wales use the Universal Credit tax on earnings
      less the tax on any trade, shared pro rata with miscellaneous income
      (_pay_and_miscellaneous_tax). For paragraph 52(3) in Merton, Newham
      and Kingston the model uses the extra tax the pay adds to the
      person's income tax, as in the income assessment.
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
    actual = person("uc_individual_earned_income_before_mif", period)
    months = suspended_months(parameters, period)
    if months > 0:
        without_floor = suspended_earnings(person, period)
        wales_universal_credit = without_floor + (
            wales_universal_credit - without_floor
        ) * (1 - months / MONTHS_IN_YEAR)
    _, _, miscellaneous_tax = _pay_and_miscellaneous_tax(person, period)
    miscellaneous = uc_earned_miscellaneous_income(person, period)
    # A qualifying payroll report replaces the whole non-trade estimate.
    # UC then deducted tax on pay alone, even if a reform excluded other income.
    _, use_report = ctr_payroll_report(person, period, parameters)
    miscellaneous_tax = where(use_report, 0, miscellaneous_tax)
    scotland_universal_credit = max_(
        0,
        actual - (miscellaneous - miscellaneous_tax),
    )

    employed, self_employed, pension = _legacy_earnings(person, period, parameters)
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
    pensions, benefits and the miscellaneous income Universal Credit counts as
    unearned, shared pro rata with the taxable ones the schemes do not count
    (Carer's Allowance Supplement and the Scottish Carer Supplement). The tax
    on the other miscellaneous income, which the schemes also count as unearned
    income, is added (_pay_and_miscellaneous_tax). earned_income_tax
    leaves out the tax that a Gift Aid shortfall brings back. So the part on a
    trade comes out of the tax on earnings here, and what the trade doesn't bear
    is added as far as it falls on pensions, benefits and, in Wales,
    counted miscellaneous income.
    """
    trade_tax = tax_on_trade_from_withdrawn_allowance(person, period, parameters)
    earnings_tax = person("uc_income_tax_on_earnings", period) - trade_tax
    # WSI 2013/3029 Sch 6 para 17 and Sch 9 para 4. Wales counts gross
    # non-earnings, but only their taxable part can bear the restored tax.
    charge = person("gift_aid_charge", period)
    withdrawn = person.empty_array()
    if (charge > 0).any():
        miscellaneous = min_(
            person("miscellaneous_income_before_trading_allowance", period),
            max_(0, person("taxable_miscellaneous_income", period)),
        )
        wales = is_wales_scheme(person.household("country", period))
        withdrawn = min_(
            tax_on_counted_income_from_withdrawn_allowance(
                person,
                period,
                parameters,
                counted_miscellaneous=where(wales, miscellaneous, 0),
            ),
            max_(0, charge - trade_tax),
        )
    other_non_savings_tax = max_(
        0,
        person("earned_income_tax", period)
        - earnings_tax_reductions(person, period, parameters)
        - max_(0, earnings_tax),
    )
    base = add(
        person, period, ["taxable_pension_income", "taxable_social_security_income"]
    ) + uc_taxable_unearned_miscellaneous_income(person, period)
    not_counted = add(person, period, NOT_COUNTED_TAXABLE_UNEARNED)
    counted_share = np.divide(
        max_(0, base - not_counted),
        base,
        out=np.ones_like(base, dtype=float),
        where=base > 0,
    )
    _, _, miscellaneous_tax = _pay_and_miscellaneous_tax(person, period)
    return other_non_savings_tax * counted_share + miscellaneous_tax + withdrawn
