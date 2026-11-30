from policyengine_uk.model_api import *


class blind_persons_allowance(Variable):
    value_type = float
    entity = Person
    label = "Blind Person's Allowance for the year"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
    documentation = (
        "The annual allowance for an eligible own claim. Supply this amount "
        "directly to include any allowance transferred by a spouse or civil "
        "partner under ITA 2007 s. 39."
    )
    unit = GBP

    def formula_2015(person, period, parameters):
        amount = parameters(
            period
        ).gov.hmrc.income_tax.allowances.blind_persons_allowance
        return person("claims_blind_persons_allowance", period) * amount
