from policyengine_uk.model_api import *


class tax_credits_previous_year_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Previous year income for Tax Credits"
    documentation = (
        "The income in the previous tax year of the person or couple who "
        "claims this year. For 2024-25, enter their income for 2023-24. Work "
        "it out by the rules of tax_credits_current_year_income: pay "
        "including statutory sick pay, and statutory maternity and paternity "
        "pay above £100 a week; self-employment income; taxable benefits; and "
        "pensions, savings, other investment income, dividends and rent after "
        "the £300 disregard. Deduct "
        "grossed-up Gift Aid and gross member pension contributions. Enter "
        "it even for a year in which Income Support, Pension Credit or another "
        "such benefit lifted the income test. The default, -1, and any other "
        "negative value mean that it is not entered. The model then assumes "
        "last year's income equals this year's, excluding calculated "
        "contributory ESA for 2015-16 to 2024-25. The calculated award is "
        "the assumed rise, so only the part above the year's rise disregard "
        "increases relevant income. Directly entered current income stands. "
        "0 is an income of nothing. An amount "
        "applies only to the year it is entered for."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.legislation.gov.uk/uksi/2002/2006/regulation/3",
    )

    def formula(benunit, period, parameters):
        # The amount belongs to one year, so suppress Core's input carry-over.
        return benunit.filled_array(-1)
