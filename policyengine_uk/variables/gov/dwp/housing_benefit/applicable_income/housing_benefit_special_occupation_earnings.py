from policyengine_uk.model_api import *


class housing_benefit_special_occupation_earnings(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Housing Benefit earnings from specified occupations"
    documentation = (
        "Annual net earnings from employments listed in the applicable GB or NI "
        "Housing Benefit earnings schedule, including the listed part-time NI "
        "Army and Police Reserve employments. Include these earnings in total "
        "employment income."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/3",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/3",
    )
