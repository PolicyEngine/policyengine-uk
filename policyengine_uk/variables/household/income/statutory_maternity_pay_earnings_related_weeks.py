from policyengine_uk.model_api import *


class statutory_maternity_pay_earnings_related_weeks(Variable):
    label = "Statutory Maternity Pay weeks at the earnings-related rate"
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/164"
    documentation = "Payable weeks in the model year from the first six weeks of the claim. Allocate cross-year weeks to the relevant year. A negative value denotes missing information."
