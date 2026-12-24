from policyengine_uk.model_api import *


class uc_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income for the Universal Credit earnings thresholds"
    documentation = (
        "The person's actual earned income for Universal Credit before income "
        "tax, National Insurance and pension contributions: employed "
        "earnings, self-employed profit (including a company's income "
        "treated as the owner's), and miscellaneous income that counts as "
        "earned. The regulations compare monthly earnings, or an average "
        "where they fluctuate; the model takes a twelfth of the year's."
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
        other_paid_work = person(
            "miscellaneous_income_before_trading_allowance", period
        ) - person("uc_unearned_miscellaneous_income", period)
        bi = parameters(period).gov.contrib.ubi_center.basic_income.interactions
        if bi.include_in_means_tests:
            other_paid_work = other_paid_work + person("basic_income", period)
        # Reg. 57(2): trades are added together, and a loss overall is nil, so
        # it never comes off pay.
        trade = (
            person("self_employment_income", period)
            + person("uc_company_self_employed_earnings", period)
            - person("uc_trading_losses_set_against_profits", period)
        )
        return (
            person("uc_gross_employed_earnings", period)
            + max_(0, other_paid_work)
            + max_(0, trade)
        )
