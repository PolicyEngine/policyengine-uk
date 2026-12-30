from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_gains import income_taxed_carried_interest


class carried_interest_taxed_as_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Carried interest taxed as income"
    documentation = (
        "The whole of the person's carried interest in the years when it is "
        "taxed as trading income (from 2026-27), of which "
        "carried_interest_profits is the taxable share. Total gains include "
        "the receipt net of any other gains and losses. HBAI income leaves capital "
        "gains out but counts this, since it deducts the tax on it."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2005/5/section/23I"

    def formula(person, period, parameters):
        return income_taxed_carried_interest(person, period, parameters)
