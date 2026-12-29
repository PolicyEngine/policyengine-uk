from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.uc_income_tax import uc_earned_miscellaneous_income


class uc_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income for the Universal Credit earnings thresholds"
    documentation = (
        "The person's actual earned income for Universal Credit before income "
        "tax, National Insurance and pension contributions: employed "
        "earnings, self-employed profit (including a company's income "
        "treated as the owner's), and miscellaneous income other than the "
        "part that is unearned (uc_unearned_miscellaneous_income). The regulations compare monthly earnings (weekly until "
        "November 2015), or an average where they fluctuate; the model takes "
        "an even share of the year's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 90(6)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/90",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 57(2)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/57",
        ),
    ]

    def formula(person, period, parameters):
        # The same earnings as uc_individual_earned_income_before_mif, without
        # its deductions for tax, National Insurance and pension
        # contributions.
        def part(name):
            # In the pence it was entered in, so that storing the parts cannot
            # move the total by a penny.
            return exact_amount(person(name, period))

        other_paid_work = exact_amount(uc_earned_miscellaneous_income(person, period))
        bi = parameters(period).gov.contrib.ubi_center.basic_income.interactions
        if bi.include_in_means_tests:
            other_paid_work = other_paid_work + part("basic_income")
        # Reg. 57(2): trades are added together, and a loss overall is nil, so
        # it never comes off pay.
        trade = (
            part("self_employment_income")
            + part("uc_company_self_employed_earnings")
            - part("uc_trading_losses_set_against_profits")
        )
        return (
            part("uc_gross_employed_earnings")
            + max_(0, other_paid_work)
            + max_(0, trade)
        )
