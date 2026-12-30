from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_income_tax import add_uc_earnings, uc_payroll_report


class uc_individual_earned_income_before_mif(Variable):
    value_type = float
    entity = Person
    label = (
        "Universal Credit earned income of the person, before the minimum income floor"
    )
    documentation = (
        "The person's actual earned income for Universal Credit: their "
        "earnings, including statutory sick, maternity and paternity pay, "
        "less allowable employment expenses and Payroll Giving donations, "
        "their own relievable pension contributions and their own "
        "income tax and National Insurance in respect of their employment "
        "and self-employment. Concurrent trade results include company "
        "income treated as self-employed earnings under regulation 77; "
        "losses and trade-only tax and NI never reduce employed earnings. "
        "The employment tax deduction can use reported payroll tax for the "
        "year. Miscellaneous earnings exclude royalties, trust income and "
        "overseas pensions counted in uc_unearned_miscellaneous_income. "
        "In Great Britain the deduction adds estimated tax on the remaining "
        "taxable earnings above pay to the reported payroll tax. "
        "The annual estimate applies without "
        "a report, for taxable basic income counted as earnings, and for "
        "mixed payroll and taxable miscellaneous earnings in Northern Ireland. "
        "The minimum income floor compares this with the net threshold. "
        "Regulation 55(4) also treats statutory adoption, "
        "shared parental, parental bereavement and neonatal care pay as "
        "employed earnings; the model has no variables for those."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 55(3)(a), (4) and (5)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        ),
        dict(
            title=(
                "Universal Credit Regulations (Northern Ireland) 2016 "
                "reg. 55(3)(a), (6)(c)"
            ),
            href="https://www.legislation.gov.uk/nisr/2016/216/regulation/55",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 57(2)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/57",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 77(3)(b) and (4)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/77",
        ),
        dict(
            title="Finance Act 2004 s. 188 (relievable pension contributions)",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/188",
        ),
    ]

    def formula(person, period, parameters):
        # The deductions are the person's own and come off only their own
        # earnings, so one partner's tax, NI or pension contributions never
        # reduce the other partner's earned income.
        # Miscellaneous income with a net loss counted as nil, so a loss does
        # not reduce pay, and before the trading allowance, an income tax
        # relief the UC earnings rules do not give (as a trade counts its
        # profit before it). uc_income_tax_on_earnings deducts the tax on it.
        # Overseas pensions, trust income and royalties within it are unearned
        # income (reg. 66(1)), so add_uc_earnings leaves
        # uc_unearned_miscellaneous_income out, and the tax on them is not
        # deducted either.
        #
        # Reg. 55(4) treats statutory sick, maternity and paternity pay as
        # employed earnings, and reg. 55(5) takes the deductions off "the
        # amount of general earnings or benefits specified in paragraphs (2)
        # to (4)". National Insurance falls on all three (ni_class_1_income)
        # and income tax on all three (employment_benefits in
        # taxable_employment_income), and both are deducted below. Leaving
        # the payments out of the earnings deducted the tax and National
        # Insurance on them from other earnings, so the award rose as the
        # payments rose.
        earnings_components = [
            "employment_income",
            "miscellaneous_income_before_trading_allowance",
            "statutory_sick_pay",
            "statutory_maternity_pay_received",
            "statutory_paternity_pay_received",
        ]
        bi = parameters(period).gov.contrib.ubi_center.basic_income.interactions
        if bi.include_in_means_tests:
            earnings_components.append("basic_income")
        # Self-employed earnings follow reg. 57(2): each trade's profit or
        # loss is added together (step 2), including a company's income
        # treated as the owner's self-employed earnings (reg. 77(3)(b)),
        # less concurrent trading losses. The income tax and National
        # Insurance paid in respect of any trade come off that total
        # (step 3) before a nil or negative result
        # becomes nil. So a trading loss, or tax on a trade a company loss
        # has cancelled, is never set against employed earnings.
        trade_income_tax = person("uc_income_tax_on_trade", period)
        trade = (
            person("self_employment_income", period)
            + person("uc_company_self_employed_earnings", period)
            - person("uc_trading_losses_set_against_profits", period)
            - trade_income_tax
            - person("uc_national_insurance_on_trade", period)
        )
        self_employed = max_(0, trade)
        # Employed earnings less the income tax and primary Class 1
        # contributions paid in respect of the employment (reg. 55(5)(b)).
        employment_tax = person("uc_income_tax_on_earnings", period) - trade_income_tax
        reported_tax, use_report = uc_payroll_report(
            person, period, parameters, non_trade_tax=employment_tax
        )
        employment_tax = where(use_report, reported_tax, employment_tax)
        employment_tax_and_national_insurance = (
            employment_tax
            + person("uc_national_insurance_on_earnings", period)
            - person("uc_national_insurance_on_trade", period)
        )
        # Reg. 55(3)(a) disregards expenses allowed under Chapter 2 of
        # Part 5 ITEPA. This input is the already-allowable amount, after
        # relevant-employment limits, not a claim for arbitrary raw costs.
        # Reg. 55(5)(c) also deducts qualifying Payroll Giving donations.
        employed = (
            add_uc_earnings(person, period, earnings_components)
            - person("employment_expenses", period)
            - person("payroll_giving", period)
            - employment_tax_and_national_insurance
        )
        # Contributions paid after the person reaches 75 are not relievable
        # (Finance Act 2004 s. 188(3)(a)), so reg. 55(5)(a) does not deduct
        # them. Reg. 55(5)(a) takes them off employed earnings and reg.
        # 57(2) step 4 off what is left of self-employed earnings.
        age_limit = parameters(
            period
        ).gov.hmrc.pensions.pension_contributions_relief_age_limit
        relievable_pension_contributions = person("pension_contributions", period) * (
            person("age", period) < age_limit
        )
        return max_(0, employed + self_employed - relievable_pension_contributions)
