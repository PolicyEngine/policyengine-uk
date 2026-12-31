from policyengine_uk.model_api import *


class pension_credit_protected_weeks(Variable):
    label = "Weeks of Pension Credit protection after tax credit closure"
    documentation = (
        "Whole weeks in this year when regulation 18(5A) applies. The person "
        "must have claimed from issue of the closure notice and before the "
        "end of one month beginning with its deadline day, without having "
        "applied for the pension at notice. Count from first entitlement "
        "until it ends or 52 weeks have passed across all years, whichever "
        "comes first. Enter each year's weeks separately. The model ignores "
        "weeks in 2024-25 because the first qualifying award begins on or "
        "after 8 June 2024 and the inputs do not say how many weeks of "
        "that year the award covers."
    )
    entity = Person
    definition_period = YEAR
    value_type = int
    quantity_type = STOCK
    unit = "week"
    reference = "https://www.legislation.gov.uk/uksi/2024/611/regulation/4/made"
