from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pension_scheme_deregistration_charge(Variable):
    value_type = float
    entity = Firm
    label = "Pension scheme de-registration charge on the firm"
    documentation = (
        "De-registration charge of 40% on the sums and market value of "
        "assets held for a pension scheme immediately before HMRC withdraws "
        "its registration (firm_deregistered_pension_scheme_assets), for "
        "which the firm is liable as the scheme administrator just before "
        "the withdrawal (Finance Act 2004 section 242). It is a charge to "
        "income tax, not corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/242"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.pension_charges.deregistration_charge_rate
        return rate * firm("firm_deregistered_pension_scheme_assets", period)
