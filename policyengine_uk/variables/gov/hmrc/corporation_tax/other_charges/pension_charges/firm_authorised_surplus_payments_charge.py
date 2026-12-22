from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_authorised_surplus_payments_charge(Variable):
    value_type = float
    entity = Firm
    label = "Authorised surplus payments charge on payments to the firm"
    documentation = (
        "Authorised surplus payments charge on surplus a registered pension "
        "scheme pays the firm as a sponsoring employer "
        "(firm_authorised_surplus_payments): 35% to 2023-24 and 25% from 6 "
        "April 2024 (Finance Act 2004 section 207). It is a charge to "
        "income tax, not corporation tax. The scheme administrator is "
        "liable and deducts it before paying the employer, so the employer "
        "bears it."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/207"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.pension_charges.authorised_surplus_payments_rate
        return rate * firm("firm_authorised_surplus_payments", period)
