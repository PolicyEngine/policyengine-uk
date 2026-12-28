from policyengine_uk.model_api import *


class firm_borne_tax(Variable):
    label = "Tax borne by the firm through prices"
    documentation = (
        "Taxes another person is liable for that the firm bears through the "
        "price of what it buys: fuel duty on its fuel, insurance premium tax "
        "on its insurance, climate change levy at the main or reduced "
        "rates on its energy and the energy bill levies in its electricity and "
        "gas bills (firm_energy_levies_borne), together with the cost of the UK ETS "
        "allowances it surrenders beyond its free allocation and the EU ETS "
        "allowance cost a Northern Ireland generator supplies. It is kept out "
        "of firm_tax and firm_only_tax, which hold the firm's statutory "
        "liability, and the supplier's or insurer's liability is not "
        "counted as well, so "
        "firm_tax plus firm_borne_tax, less firm_uk_ets_cost and "
        "firm_eu_ets_allowance_cost (which are not taxes), summed over firms with firm_weight, is a valid receipts "
        "sum; for the Renewables Obligation, met mostly with certificates, "
        "that is in the national accounts sense, not cash paid to a public "
        "body. firm_tax_change_total adds the weighted "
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
        "firm_climate_change_levy_borne",
        "firm_energy_levies_borne",
        "firm_uk_ets_cost",
        "firm_eu_ets_allowance_cost",
    ]
