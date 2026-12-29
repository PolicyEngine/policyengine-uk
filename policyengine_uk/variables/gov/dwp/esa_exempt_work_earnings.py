import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.utils.employee_ni import (
    annual_director_ni,
    by_employee_schedule,
    director_paydays,
    primary_class_1_on_pay,
)
from policyengine_uk.utils.income_tax import calc_main_income_tax
from policyengine_uk.utils.single_precision import exact_amount, whole_pence
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_contracted_out_earnings import (
    monthly_rebate_band,
)


class esa_exempt_work_earnings(Variable):
    value_type = float
    entity = Person
    label = "Weekly earnings for the ESA exempt work limits"
    documentation = (
        "A claimant's earnings in a week, which ESA Regs 2008 reg 45(2) and "
        "(4) compare with the exempt work earnings limits. They are worked "
        "out under the rules for calculating earnings for income-related ESA "
        "(DMG 41189; regs 92 to 99), and divided by 52. "
        "Employment (reg 96(3)): gross pay less the income tax and primary "
        "Class 1 contributions deducted from it and half the person's "
        "occupational and personal pension contributions. The regulation "
        "takes the tax and contributions actually deducted, which the "
        "model's inputs do not record. The model approximates them on the "
        "pay alone. Income tax: the rates on the pay less allowable "
        "employment deductions (expenses and Payroll Giving donations) and "
        "employee pension contributions (net pay arrangements), "
        "above the personal and blind person's allowances, less the married "
        "couple's allowance reduction up to that tax. The allowances are the "
        "person's own, so other income, and anything else that moves adjusted "
        "net income (such as a loss from another trade), can still change "
        "them through the personal allowance taper. But the tax on other "
        "income never comes off the pay, a self-employment loss is never "
        "deducted from the pay, and credits settled through a tax return "
        "(such as foreign tax credit relief) are not taken off it. Class 1: "
        "the main and additional primary rates on the pay between the primary "
        "threshold and the upper earnings limit and above it. The model "
        "spreads pay evenly across month ends from April to March and uses "
        "the additional rate in force on each payday, and leaves out paydays "
        "outside the ages of liability (ni_class_1_primary_liable). A full-year "
        "category A director pays the annual rates for directors in the years "
        "that have them (2022-23 and 2023-24), on the pay of the same paydays. "
        "Statutory "
        "sick, maternity and paternity pay are not earnings (reg 95(2)(b)), "
        "so they add neither to the pay nor to the tax and contributions "
        "taken off it. A second job taxed at the basic "
        "rate through PAYE would leave lower net earnings than this. "
        "Self-employment (reg 98(3) and reg 99): the profit less a notional "
        "income tax at the basic rate (the Scottish basic rate for a Scottish "
        "taxpayer) on the profit above the personal and blind person's "
        "allowances, notional Class 4 contributions at the main rate between "
        "the lower and upper profits limits, notional Class 2 contributions "
        "until 5 April 2024 (reg 99(3)(a)), and half the personal pension "
        "contributions. The model gives personal pension contributions to "
        "self-employment when there is a profit and to employment otherwise. "
        "A loss in one employment is not set against earnings from another "
        "(reg 98(11)), so a self-employment loss counts as nil. The notional "
        "Class 4 is on the profit itself, reg 99(4)'s chargeable income: "
        "capital allowances, the trading allowance and losses from another "
        "trade or an earlier period do not come off it (reg 98(5)(a), (b) "
        "and (d), and (11)), so the Class 4 profits the shared "
        "ni_class_4_main is charged on are not used. The notional "
        "National Insurance reads the model's Class 2 and Class 4 parameters "
        "for the year. A spouse who gives up part of their personal "
        "allowance to the other (ITA 2007 s. 55B(6)) has the reduced "
        "allowance applied; the other spouse's Marriage Allowance tax "
        "reduction and the other reliefs reg 99(1) allows are not applied. "
        "Enter this variable directly for actual net "
        "earnings, for example where PAYE deducted a different amount or the "
        "regulations' averaging periods give a different figure."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/95",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/96",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/98",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/99",
        "https://assets.publishing.service.gov.uk/media/689db34d1fedc616bb13399c/dmg-ch-41.pdf",
    )

    def formula(person, period, parameters):
        without = assessed_without_carried_interest(
            person, period, "esa_exempt_work_earnings"
        )
        if without is not None:
            return without
        p = parameters(period)
        income_tax = p.gov.hmrc.income_tax
        rates = income_tax.rates
        scottish = person("pays_scottish_income_tax", period)
        allowances = add(
            person,
            period,
            [
                "personal_allowance",
                "blind_persons_allowance",
                "blind_persons_allowance_from_claim",
            ],
        )
        profit = max_(0, person("self_employment_income", period))
        personal_pension = person("personal_pension_contributions", period)
        personal_pension_from_profit = where(profit > 0, personal_pension, 0)

        pay = person("employment_income", period)
        nics = p.gov.hmrc.national_insurance

        def net_pay(directors):
            tax_on_pay, class_1_on_pay, pension_from_pay = esa_pay_deductions(
                person, period, parameters, directors
            )
            net = max_(0, pay - tax_on_pay - class_1_on_pay - pension_from_pay / 2)
            # Add the exact pence that the stored 32-bit amounts stand for.
            return exact_amount(net)

        # Self-employment, reg 98(3) and reg 99. Reg 99(1): tax at the basic
        # rate on the profit less the personal reliefs. The UK basic rate is
        # the first UK band; the Scottish basic rate is the first Scottish
        # band, or the second once the starter rate came in on 6 April 2018.
        # Welsh PAYE applies to pay, but reg. 99 names only a Scottish
        # exception to the UK basic rate for trading profits.
        scottish_rates = rates.scotland.rates.rates
        scottish_basic_rate = (
            scottish_rates[1] if period.start.year >= 2018 else scottish_rates[0]
        )
        basic_rate = where(scottish, scottish_basic_rate, rates.uk.rates[0])
        notional_tax = basic_rate * max_(0, profit - allowances)
        # Reg 99(3)(b): Class 4 at the main rate on the chargeable income
        # between the profits limits. Chargeable income (reg 99(4)) is the
        # reg 98 profit, before capital allowances and the trading allowance
        # (reg 98(5)(a) and (b)) and with no loss from another trade or an
        # earlier period set against it (reg 98(5)(d) and (11)), so the
        # shared ni_class_4_main, charged on ni_class_4_profits, is not used.
        class_4 = nics.class_4
        class_4_band = max_(
            0,
            min_(profit, class_4.contribution_scale.components[2].threshold)
            - class_4.contribution_scale.components[1].threshold,
        )
        notional_class_4 = (
            person("ni_class_4_liable", period)
            * class_4.contribution_scale.components[1].rate
            * class_4_band
        )
        # Reg 99(3)(a), until 5 April 2024: Class 2 at the weekly rate unless
        # the profit is below the small profits threshold or, from 6 April
        # 2022, at or below the lower profits threshold (SSCBA 1992
        # s.11(4)(a)), which SI 2022/1329 wrote into reg 99(3)(a) with effect
        # from 6 April 2022 (reg 1).
        class_2_rule = p.gov.dwp.ESA.income.self_employment_class_2
        profit_pence = whole_pence(profit)
        class_2_due = where(
            class_2_rule.above_lower_profits_threshold,
            profit_pence > whole_pence(nics.class_2.lower_profits_threshold),
            profit_pence >= whole_pence(nics.class_2.small_profits_threshold),
        )
        notional_class_2 = (
            class_2_rule.deducted
            * class_2_due
            # The weeks the person's age leaves payable (SSCBA 1992 s.11(7)),
            # up to the 52 this weekly figure is averaged over.
            * min_(person("ni_class_2_weeks", period), WEEKS_IN_YEAR)
            * nics.class_2.flat_rate
        )
        net_profit = max_(
            0,
            profit
            - notional_tax
            - notional_class_4
            - notional_class_2
            - personal_pension_from_profit / 2,
        )
        exact_net_pay = by_employee_schedule(person, period, parameters, net_pay)
        return (exact_net_pay + exact_amount(net_profit)) / WEEKS_IN_YEAR


def esa_pay_deductions(person, period, parameters, directors=None):
    """PAYE, employee Class 1 and pension contributions allocated to wages.

    ``directors`` is the annual schedule for full-year category A directors, or
    None for the ordinary employee rates (see by_employee_schedule)."""
    p = parameters(period)
    income_tax = p.gov.hmrc.income_tax
    rates = income_tax.rates
    allowances = add(
        person,
        period,
        [
            "personal_allowance",
            "blind_persons_allowance",
            "blind_persons_allowance_from_claim",
        ],
    )
    profit = max_(0, person("self_employment_income", period))
    personal_pension = person("personal_pension_contributions", period)
    personal_pension_from_profit = where(profit > 0, personal_pension, 0)
    employee_pension = person("employee_pension_contributions", period)

    # Employment, reg 96(3): PAYE and primary Class 1 on the pay alone.
    # Statutory sick, maternity and paternity pay are not earnings (reg
    # 95(2)(b)), so the shared bases are not used: taxable employment
    # income includes statutory sick and maternity pay, and the Class 1
    # base (ni_class_1_income) includes all three.
    pay = person("employment_income", period)
    taxable_pay = max_(0, pay - person("employment_deductions", period))
    taxable_pay_after_pension = max_(
        0, taxable_pay - min_(employee_pension, taxable_pay)
    )
    taxed_pay = max_(0, taxable_pay_after_pension - allowances)
    tax_on_pay = calc_main_income_tax(person, period, rates, taxed_pay)
    # The married couple's allowance reduction, given through the tax
    # code, up to the tax on the pay itself. The shared capped_mcad is
    # capped against the person's whole liability, which other income
    # and losses move.
    mca_reduction = person("married_couples_allowance_deduction", period)
    tax_on_pay = max_(0, tax_on_pay - mca_reduction)
    if directors is None:
        class_1_on_pay = primary_class_1_on_pay(person, period, parameters, pay)
        class_1 = p.gov.hmrc.national_insurance.class_1
        rate = class_1.contracted_out.employee_rate
        if rate:
            # Use actual contributions where the bases agree. Otherwise keep
            # statutory pay out of both the ordinary charge and the rebate.
            member = person("is_in_contracted_out_pension_scheme", period)
            band = monthly_rebate_band(person, period, class_1, pay)
            months = sum(
                person("ni_class_1_primary_liable", month)
                for month in period.get_subperiods(MONTH)
            )
            class_1_on_pay = where(
                member & (pay == person("ni_class_1_income", period)),
                person("ni_class_1_employee", period),
                max_(0, class_1_on_pay - months * band * rate),
            )
    else:
        # A director's contributions come off the pay at the director's own rates.
        share = director_paydays(person, period) / MONTHS_IN_YEAR
        class_1_on_pay = annual_director_ni(
            directors.employee_scale, pay * share
        ).astype(np.float32)
    pension_from_pay = (
        employee_pension + personal_pension - personal_pension_from_profit
    )
    return tax_on_pay, class_1_on_pay, pension_from_pay
