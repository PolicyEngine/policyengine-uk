from policyengine_uk.model_api import *


class housing_benefit_permitted_work_determined(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit exempt work determination"
    documentation = (
        "Whether the Secretary of State in Great Britain or the Department "
        "in Northern Ireland is satisfied that the person undertakes exempt "
        "work. Supply the decision separately for each working partner."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )
