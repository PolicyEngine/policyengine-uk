from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_unauthorised_payments_surcharge(Variable):
    value_type = float
    entity = Firm
    label = "Unauthorised payments surcharge on the firm"
    documentation = (
        "Unauthorised payments surcharge of 15% on surchargeable "
        "unauthorised employer payments to or in respect of the firm "
        "(firm_surchargeable_unauthorised_payments_received), for which the "
        "employer is liable on top of the unauthorised payments charge "
        "(Finance Act 2004 sections 209 and 213). It is a charge to income "
        "tax, not corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2004/12/section/209",
        "https://www.legislation.gov.uk/ukpga/2004/12/section/213",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.pension_charges.unauthorised_payments_surcharge_rate
        return rate * firm("firm_surchargeable_unauthorised_payments_received", period)
