from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount


class uc_unearned_miscellaneous_income(Variable):
    value_type = float
    entity = Person
    label = "Miscellaneous income that Universal Credit counts as unearned"
    documentation = (
        "The part of miscellaneous_income that falls within regulation 66(1) "
        "of the Universal Credit Regulations 2013: overseas pensions "
        "(sub-paragraphs (a) and (da)), income from a trust (sub-paragraph "
        "(j)), and royalties and similar income taxable under Part 5 of the "
        "Income Tax (Trading and Other Income) Act 2005 (sub-paragraph (m)). "
        "Three inputs supply it, all nil by default. They are parts of "
        "miscellaneous_income, so together they count up to that income, and "
        "nothing when it is a net loss. The rest of miscellaneous_income, "
        "such as odd jobs and spare-time work, stays in earnings (regulation "
        "52(a)(iii), any other paid work). So does income charged under Part 5 "
        "Chapter 8 (income_not_otherwise_charged), because the model does not "
        "know which of it is pay for work."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 66(1)(a), (da), (j) and (m)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 67",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/67",
        ),
        dict(
            title="State Pension Credit Act 2002 s. 16(1)(g)",
            href="https://www.legislation.gov.uk/ukpga/2002/16/section/16",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 52",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/52",
        ),
        dict(
            title="Universal Credit Regulations (Northern Ireland) 2016 reg. 66(1)",
            href="https://www.legislation.gov.uk/nisr/2016/216/regulation/66",
        ),
    ]

    def formula(person, period, parameters):
        miscellaneous = person("miscellaneous_income_before_trading_allowance", period)
        parts = sum(
            max_(0, exact_amount(person(source, period)))
            for source in [
                "miscellaneous_income_from_overseas_pensions",
                "miscellaneous_income_from_trusts",
                "miscellaneous_income_from_royalties",
            ]
        )
        # Count the rest in whole pence. Each amount is stored to about seven
        # figures, so parts that make up the whole can add to a fraction of a
        # penny less: then they are the whole, and no trace of earnings is
        # left. A rest of a penny is earnings.
        rest_in_pence = np.round((exact_amount(miscellaneous) - parts) * 100)
        is_whole = (parts > 0) & (rest_in_pence <= 0)
        return where(is_whole, miscellaneous, parts)
