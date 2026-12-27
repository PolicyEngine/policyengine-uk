from policyengine_uk.model_api import *


class firm_borne_tax(Variable):
    label = "Tax borne by the firm through prices"
    documentation = (
        "Taxes another person is liable for that the firm bears through the "
        "price of what it buys: fuel duty on its fuel and insurance premium "
        "tax on its insurance. It is kept out of firm_tax and "
        "firm_only_tax, which hold the firm's statutory liability, and the "
        "supplier's or insurer's liability is not modelled as well, so "
        "firm_tax plus firm_borne_tax, summed over firms with firm_weight, "
        "is a valid receipts sum. firm_tax_change_total adds the weighted "
        "change in it. There is no corporation tax feedback: supplied "
        "profits are already net of these costs. To add a tax borne through "
        "prices, add its variable to the list."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_fuel_duty_borne",
        "firm_insurance_premium_tax_borne",
    ]
