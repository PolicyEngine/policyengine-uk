from policyengine_uk.model_api import *


class isa_cash_interest_flat_rate_charge(Variable):
    value_type = float
    entity = Person
    label = "Final charge on cash interest in non-cash ISAs"
    documentation = "Final manager charge on cash interest in non-cash ISAs under a reform. Regulations 1 and 12 of SI 2026/1218 revoke the proposed charge from 6 April 2027. When a reform enables the charge, it enters government and household taxes separately from ordinary Income Tax."
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    reference = "https://www.legislation.gov.uk/uksi/2026/1218/made"

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc
        if not p.isa.cash_interest_charge.in_effect:
            return 0
        interest = max_(person("non_cash_isa_cash_interest", period), 0)
        return interest * p.income_tax.rates.savings.basic
