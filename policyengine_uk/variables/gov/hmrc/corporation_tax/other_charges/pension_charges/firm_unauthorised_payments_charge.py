from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_unauthorised_payments_charge(Variable):
    value_type = float
    entity = Firm
    label = "Unauthorised payments charge on the firm"
    documentation = (
        "Unauthorised payments charge of 40% on unauthorised employer "
        "payments a registered pension scheme makes to or in respect of the "
        "firm as a sponsoring employer (firm_unauthorised_payments_received), "
        "for which the employer is liable (Finance Act 2004 section 208). "
        "It is a charge to income tax, not corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/208"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.pension_charges.unauthorised_payments_rate
        return rate * firm("firm_unauthorised_payments_received", period)
