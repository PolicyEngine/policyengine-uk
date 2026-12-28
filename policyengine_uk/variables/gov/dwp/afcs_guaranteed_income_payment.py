from policyengine_uk.model_api import *


class afcs_guaranteed_income_payment(Variable):
    value_type = float
    entity = Person
    label = "Independently qualifying guaranteed income payment"
    documentation = "Enter the independently qualifying guaranteed income payment included in afcs. Income Support assumes one payment if omitted. Leave payments sharing a disregard under paragraph 16(cc) together."
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/16"
