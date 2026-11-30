from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._bsp_award import has_bsp_claim


class bsp(Variable):
    value_type = float
    entity = Person
    label = "Bereavement Support Payment"
    documentation = (
        "Initial payment and monthly instalments received in the tax year. "
        "Uses the reported amount when death date, relationship or contribution "
        "status is missing."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/19/part/5",
        "https://www.legislation.gov.uk/uksi/2017/410/contents",
    )

    def formula(person, period, parameters):
        return where(
            has_bsp_claim(person, period),
            person("bsp_lump_sum", period) + person("bsp_instalments", period),
            person("bsp_reported", period),
        )
