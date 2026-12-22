from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_tonnage_tax_payment_in_lieu_of_training(Variable):
    value_type = float
    entity = Firm
    label = "Firm tonnage tax payments in lieu of training"
    documentation = (
        "Payments in lieu of training a tonnage tax company makes for each "
        "month of required officer trainee training it did not provide "
        "(firm_tonnage_tax_training_shortfall_months): £1,421 a month from "
        "1 October 2023 and £1,705 from 1 October 2025, day-weighted over "
        "the financial year from 1 April. They are paid to the Maritime "
        "Training Trust, not to HMRC, and are not tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2000/2129/regulation/15",
        "https://www.legislation.gov.uk/uksi/2000/2129/regulation/16",
    )

    def formula(firm, period, parameters):
        amount = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.tonnage_tax.payment_in_lieu_of_training
        months = firm("firm_tonnage_tax_training_shortfall_months", period)
        return amount * months
