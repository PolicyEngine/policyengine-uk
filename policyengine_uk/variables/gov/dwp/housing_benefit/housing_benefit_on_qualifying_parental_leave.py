from policyengine_uk.model_api import *


class housing_benefit_on_qualifying_parental_leave(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Treated as working during parental leave for Housing Benefit childcare"
    documentation = (
        "Enter for maternity, paternity, adoption, shared parental or parental "
        "bereavement leave within the relevant period under regulation 28(14). "
        "The person must have been in remunerative work the preceding week "
        "and meet the qualifying pay or support conditions. Annual statutory "
        "pay alone does not establish previous work or the dates of leave."
    )
    reference = "https://www.legislation.gov.uk/uksi/2006/213/regulation/28"
