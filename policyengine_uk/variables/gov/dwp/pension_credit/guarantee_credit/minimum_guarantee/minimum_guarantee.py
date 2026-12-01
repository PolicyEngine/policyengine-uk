from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import annual_cash


class minimum_guarantee(Variable):
    label = "Minimum Guarantee"
    documentation = "The Minimum Guarantee informs the Pension Credit Guarantee Credit amount. Pensioners usually have their annual income increased to this amount by Pension Credit."
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        self.dtype = np.float64

    def formula(benunit, period, parameters):
        return benunit("standard_minimum_guarantee", period) + annual_cash(
            benunit("additional_minimum_guarantee", period)
        )
