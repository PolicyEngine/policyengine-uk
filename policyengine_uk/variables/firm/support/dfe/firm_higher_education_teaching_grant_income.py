from policyengine_uk.model_api import *


class firm_higher_education_teaching_grant_income(Variable):
    value_type = float
    entity = Firm
    label = "Higher education teaching grants received"
    documentation = (
        "An amount supplied, not a computed rule: recurrent teaching grants "
        "the firm received in the year as a higher education provider from "
        "the Office for Students (England), the Scottish Funding Council or "
        "Medr (Wales). Each funder works the grant out with the provider's "
        "own student numbers and factors, so the provider supplies the "
        "amount. Revenue for a service sold to the state, not support: a "
        "term of the firm_public_service_income memo, which is in no total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.officeforstudents.org.uk/for-providers/finance-and-funding/recurrent-funding/funding-allocations/"
