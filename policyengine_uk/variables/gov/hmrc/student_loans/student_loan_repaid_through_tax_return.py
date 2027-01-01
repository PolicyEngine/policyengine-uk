from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_allocation import taxable_dividends_in_pence
from policyengine_uk.utils.pensions import trading_profits_before_losses
from policyengine_uk.utils.property_businesses import separate_profits
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.student_loan_interest import (
    total_income_before_job_expenses_exceeds,
)


class student_loan_repaid_through_tax_return(Variable):
    value_type = bool
    entity = Person
    label = "Repays any student loan through a tax return"
    documentation = (
        "Whether the person files a Self Assessment return, so that any student "
        "loan repayment is worked out on total income for the year too (SI "
        "2009/470 reg. 29) and not on each month's Class 1 earnings alone (reg. "
        "44). The larger of the two is what the person repays in the year. It is "
        "true for anyone entered with files_tax_return, and for anyone who meets "
        "a test that HMRC publishes and the model can apply: a trade with receipts "
        "above the trading allowance, or a trading loss set against other income; "
        "carried interest taxed as the profits of a trade, from 2026-27; "
        "rent over £2,500 after expenses or £10,000 before them, or from a lodger "
        "over the rent-a-room limit; other untaxed income, such as tips, of £2,500 "
        "or more together with any rent after expenses; interest and dividends of "
        "£10,000 or more before tax, which until 2015-16 includes the tax credit "
        "on dividends; job expenses over £2,500 until 2027-28; capital gains "
        "above the annual exempt amount; the pension annual allowance charge; work "
        "through their own company under the off-payroll working rules; the High "
        "Income Child Benefit Charge until 2023-24; total income before job "
        "expenses over £100,000 until 2022-23 and £150,000 in 2023-24; and in "
        "2015-16 a State Pension above the Personal Allowance with no pay or "
        "private pension. "
        "Anyone else is taken not to file. To say that they do, enter "
        "files_tax_return and not this variable: a value entered here for one "
        "person stops the test for everyone else in the simulation."
    )
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/28",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/29",
        "https://www.legislation.gov.uk/ukpga/1970/9/section/8",
        "https://www.gov.uk/hmrc-internal-manuals/self-assessment-manual/sam100050",
        "https://www.gov.uk/hmrc-internal-manuals/self-assessment-manual/sam100060",
        "https://www.gov.uk/check-if-you-need-tax-return",
        "https://www.gov.uk/self-assessment-tax-returns/who-must-send-a-tax-return",
        "https://www.gov.uk/rent-room-in-your-home/the-rent-a-room-scheme",
    ]

    def formula(person, period, parameters):
        hmrc = parameters(period).gov.hmrc
        p = hmrc.self_assessment

        def pence(name):
            return whole_pence(person(name, period))

        # HMRC counts receipts before expenses. They are at least the profit.
        receipts = max_(
            pence("self_employment_gross_receipts"), pence("self_employment_income")
        )
        trades = (
            (receipts > whole_pence(hmrc.income_tax.allowances.trading_allowance))
            | (trading_profits_before_losses(person, period, hmrc) > 0)
            | (person("trade_loss_relief_against_general_income", period) > 0)
            | (person("carried_interest_profits", period) > 0)
        )
        # The property allowance is no expense, so it doesn't come off here.
        lodger_rent = pence("taxable_rent_a_room_income")
        rent_after_expenses = where(
            person("overseas_property_income", period) != 0,
            whole_pence(separate_profits(person, period)),
            pence("property_income")
            + lodger_rent
            - pence("deductible_property_finance_costs"),
        )
        lets_property = (
            (lodger_rent > 0)
            | (rent_after_expenses > whole_pence(p.rent_after_expenses))
            | (pence("property_rental_income") > whole_pence(p.rent_before_expenses))
        )
        savings_and_dividends = pence(
            "taxable_savings_interest_income"
        ) + taxable_dividends_in_pence(person, period, hmrc.income_tax)
        # Tips and other untaxed income count together with rent. Rent alone has the
        # test above, and a loss on rent takes nothing off.
        other_untaxed = max_(pence("miscellaneous_income"), 0)
        has_other_untaxed_income = (other_untaxed > 0) & (
            other_untaxed + max_(rent_after_expenses, 0)
            >= whole_pence(p.other_untaxed_income)
        )
        job_expenses = pence("employment_expenses")
        no_paye_income = (
            pence("taxable_employment_income") + pence("taxable_pension_income") <= 0
        )
        other_income = (
            (savings_and_dividends >= whole_pence(p.savings_and_dividends))
            | has_other_untaxed_income
            # HMRC measures total income before tax reliefs, so job expenses go
            # back in.
            | total_income_before_job_expenses_exceeds(
                p.total_income, person, period, parameters
            )
            | (
                p.untaxed_state_pension
                & no_paye_income
                & (pence("state_pension") > pence("personal_allowance"))
            )
        )
        # Gains above the exempt amount are always taxed.
        has_gains = pence("capital_gains") > whole_pence(hmrc.cgt.annual_exempt_amount)
        owes_charge = p.high_income_child_benefit_charge & (
            person("CB_HITC", period) > 0
        )
        has_pension_charge = pence("pension_annual_allowance_chargeable_amount") > 0
        # HMRC wants a return from an off-payroll worker who repays a student loan.
        chapter = person("owned_company_intermediary_earnings_chapter", period)
        works_off_payroll = (chapter == chapter.possible_values.CHAPTER_8) | (
            chapter == chapter.possible_values.CHAPTER_10
        )
        return (
            person("files_tax_return", period)
            | trades
            | lets_property
            | other_income
            | (job_expenses > whole_pence(p.job_expenses))
            | has_gains
            | has_pension_charge
            | works_off_payroll
            | owes_charge
        )
