from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._bsp_award import bsp_award


class bsp_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Bereavement Support Payment initial payment"
    documentation = "The one-off initial payment in the tax year of a qualifying claim."
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2017/410/regulation/3"

    def formula(person, period, parameters):
        return bsp_award(person, period, parameters)[0]
