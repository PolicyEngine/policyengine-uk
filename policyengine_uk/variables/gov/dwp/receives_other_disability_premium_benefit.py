from policyengine_uk.model_api import *


class receives_other_disability_premium_benefit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Receives another benefit qualifying for the disability premium"
    documentation = (
        "Supply for the person to whom a qualifying mobility supplement, "
        "long-term incapacity benefit or paid "
        "Working Tax Credit disability or severe disability element relates. "
        "Apply the relevant scheme's claimant and partner conditions. "
        "A family tax credit total does not identify the qualifying person."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/12",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/1/paragraph/14",
    )
