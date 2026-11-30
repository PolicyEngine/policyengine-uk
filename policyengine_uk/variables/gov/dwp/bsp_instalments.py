from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._bsp_award import bsp_award


class bsp_instalments(Variable):
    value_type = float
    entity = Person
    label = "Bereavement Support Payment monthly instalments"
    documentation = (
        "Instalments paid in the tax year, including any arrears due at the claim date."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2017/410/regulation/3"

    def formula(person, period, parameters):
        return bsp_award(person, period, parameters)[1]
