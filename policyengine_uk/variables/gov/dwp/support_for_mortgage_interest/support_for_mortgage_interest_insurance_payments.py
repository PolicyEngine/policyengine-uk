from policyengine_uk.model_api import *


class support_for_mortgage_interest_insurance_payments(Variable):
    value_type = float
    entity = BenUnit
    label = "mortgage payment protection insurance received"
    documentation = (
        "What the family received in the year from insurance against being "
        "unable to pay the mortgage, for the payments on it, while the loan is "
        "payable. Count it separately for each period that the loan is worked "
        "out for: an assessment period, which is a month, on Universal Credit, "
        "and a week on Income Support, income-based Jobseeker's Allowance or "
        "income-related Employment and Support Allowance. Insurance cannot take "
        "a period's loan below nil, so count no more for it than its loan "
        "before insurance: at the standard interest rate in force then, a "
        "twelfth of a full year's loan for a month, a 52nd for a week. For "
        "£1,000 that covers one period, when the loan is £3,660 a year, enter "
        "305 on Universal Credit and 70.38 on an older benefit. "
        "Add the periods up before rounding to the penny. If insurance covers "
        "every payment in full, enter the loan the model gives without "
        "insurance, or any larger amount. It does not come off the loan for a "
        "claimant of Pension Credit. Nothing else in the model reads it."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/uksi/2017/725/regulation/14A",)
