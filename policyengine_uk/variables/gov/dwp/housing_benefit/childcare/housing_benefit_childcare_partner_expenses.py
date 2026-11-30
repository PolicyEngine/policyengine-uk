from policyengine_uk.model_api import *


class housing_benefit_childcare_partner_expenses(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "GBP"
    label = "Childcare payments between partners"
    documentation = (
        "Payments between the claimant and partner for a child for whom either is responsible. Include this amount once in "
        "the child’s childcare_expenses total and report it in only one category."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
