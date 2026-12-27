from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.carers_class_1 import carers_class_1
from policyengine_uk.utils.class_2 import class_2_liable
from policyengine_uk.utils.income_tax import calc_main_income_tax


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
        "Class 1 contributions deducted from it. An entered ni_class_1_employee "
        "comes off as it is. Without an entry the model deducts its own "
        "employee NI, which charges April's weekly threshold and rate on pay "
        "spread evenly over the year. In 2022–23 and 2023–24 the threshold or "
        "the rate changed after April, so in Great Britain it works out twelve "
        "equal monthly deductions at the amounts in force on each payday, each "
        "rounded to the nearest penny with an exact halfpenny dropped. For a "
        "declared full-year category A director in Great Britain it rounds the "
        "annual contribution once, from 2015–16 to 2026–27. A reform of the "
        "main rate, the thresholds or the Class 1 calculation uses modelled "
        "employee NI. Net earnings "
        "are then spread over 52 weeks. The law deducts the tax "
        "actually withheld; the model approximates it as the tax PAYE would "
        "take on a standard code if the pay were the person's only income "
        "(pay less net-pay pension contributions and the personal allowance, "
        "at UK, Scottish or Welsh rates). That also avoids a circularity, "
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
        "omitted with compulsory Class 2, whose flat rate is nil from "
        "2024-25. Class 2 counts the weeks up to the one in which State "
        "Pension age is reached (ni_class_2_weeks). Class 4 uses "
        "ni_class_4_liable: reaching State Pension age during the tax year "
        "leaves that year's contributions payable.\n\n"
        "Care charges (regs. 10(3)(b) and 13(3) and Schedule 3): what the "
        "carer pays for care while at work, entered as "
        "carers_allowance_care_charges, comes off last, up to half of net "
        "earnings. Carer Support Payment has the same rule (SSI 2023/302 "
        "Schedule 2). They don't come off in Northern Ireland, whose own "
        "regulations (SR 1996/520) have not been read on this point. Not modelled: the Schedule 1 disregards."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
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
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 Schedule 3",
            href="https://www.legislation.gov.uk/uksi/1996/2745/schedule/3",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 11(7)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/11",
        ),
        dict(
            title="Social Security (Contributions) Regulations 2001 reg. 12(1)",
            href="https://www.legislation.gov.uk/uksi/2001/1004/regulation/12",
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

        # Recover pennies before subtracting in float64. Otherwise a float32
        # subtraction can put net earnings just below a whole weekly penny.
        # Employment: PAYE on the pay alone (reg. 10(4)(a)).
        pay = exact_amount(person("employment_income", period))
        employee_pension = exact_amount(
            person("employee_pension_contributions", period)
        )
        taxable_pay = max_(0, pay - employee_pension)
        pay_tax = calc_main_income_tax(
            person, period, income_tax.rates, max_(0, taxable_pay - personal_allowance)
        )
        country = person.household("country", period).decode_to_str()
        northern_ireland = country == "NORTHERN_IRELAND"
        primary_class_1 = carers_class_1(person, period, parameters)
        if northern_ireland.any():
            primary_class_1 = where(
                northern_ireland,
                exact_amount(person("ni_class_1_employee", period)),
                primary_class_1,
            )

        # Self-employment: notional basic-rate tax and main-rate Class 4
        # (reg. 14(1)-(2)). The tax is on the profit as if it were the only
        # income, less the full personal allowance.
        profit = max_(0, exact_amount(person("self_employment_income", period)))
        # Welsh PAYE applies to pay, but reg. 14(1) names only a Scottish
        # exception to the UK basic rate for trading profits.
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
        trading_tax = basic_rate * max_(0, profit - personal_allowance)
        trading_class_4 = (
            person("ni_class_4_liable", period)
            * class_4.contribution_scale.components[1].rate
            * max_(
                0,
                min_(profit, class_4.contribution_scale.components[2].threshold)
                - class_4.contribution_scale.components[1].threshold,
            )
        )
        # Reg. 14(2)(a), omitted from 6 April 2024: the Class 2 contributions
        # payable on the chargeable profit (SSCBA 1992 s. 11), on the
        # profit itself rather than ni_class_2's base after capital
        # allowances. The flat rate is nil from 2024-25.
        class_2 = p.national_insurance.class_2
        trading_class_2 = (
            person("ni_class_2_weeks", period)
            * class_2_liable(profit, class_2)
            * np.float64(class_2.flat_rate)
        )

        # Regs. 10(4)(b) and 13(1)(b)(ii), (4)(c) and (10)(b): one half of
        # combined contributions and premiums (DMG 15386).
        pension_share = parameters(
            period
        ).gov.dwp.carers_allowance.pension_contribution_deduction_rate
        pension_deduction = pension_share * exact_amount(
            person("pension_contributions", period)
        )
        net_earnings = max_(
            0,
            pay
            - pay_tax
            - primary_class_1
            + profit
            - trading_tax
            - trading_class_4
            - trading_class_2
            - pension_deduction,
        )
        # Regs. 10(3)(b) and 13(3)(b) and Schedule 3: charges for care while
        # the carer works, up to half of net earnings.
        # SI 1996/2745 and SSI 2023/302 cover Great Britain only.
        care_charges = where(
            northern_ireland,
            0,
            max_(0, exact_amount(person("carers_allowance_care_charges", period))),
        )
        maximum_share = parameters(
            period
        ).gov.dwp.carers_allowance.care_charges_maximum_share
        return net_earnings - min_(care_charges, maximum_share * net_earnings)
