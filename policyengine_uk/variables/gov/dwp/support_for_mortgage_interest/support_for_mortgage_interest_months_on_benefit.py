from policyengine_uk.model_api import *


class support_for_mortgage_interest_months_on_benefit(Variable):
    value_type = float
    entity = BenUnit
    label = "months in a row on the qualifying benefit when the year starts"
    documentation = (
        "How many months in a row the claimant had been entitled to Universal "
        "Credit, or to one of the older benefits, when the tax year started. "
        "Support for Mortgage Interest starts after a waiting period: three "
        "months of Universal Credit (nine before 3 April 2023), or 39 weeks, "
        "which is nine months, of Income Support, income-based Jobseeker's "
        "Allowance or income-related Employment and Support Allowance. Pension "
        "Credit has none. The default of 12 means the wait is over. Enter 0 for "
        "someone whose benefit starts with the year. Someone who already had the "
        "loan on an older benefit and moved to Universal Credit within a month "
        "does not wait again, so keep 12. Since 3 April 2023 a couple also has "
        "no wait, so keep 12, where they claim Universal Credit together and "
        "either of them has the loan on Pension Credit, or had it on Pension "
        "Credit that ended less than a month before. The same goes for a "
        "claimant whose Universal Credit starts again within six months, or "
        "whose older benefit starts again within 52 weeks. "
        "For a move to Universal Credit before the wait ends, enter the months "
        "already served on the older benefit at the start of the year. Enter the "
        "older award too, also if it ended before the year. "
        "GOV.UK counts three months across both benefits. The model follows "
        "regulation 21(5) and counts 273 days (39 weeks) from the start of the "
        "older benefit."
    )
    definition_period = YEAR
    unit = "month"
    default_value = 12
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/9",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/21",
    )
