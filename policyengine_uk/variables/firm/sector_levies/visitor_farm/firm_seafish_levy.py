from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# category: quantity input
QUANTITIES = {
    "sea_fish": "firm_seafish_sea_fish_kg",
    "cockles_mussels": "firm_seafish_cockles_mussels_kg",
    "whelks": "firm_seafish_whelks_kg",
    "pelagic_fish": "firm_seafish_pelagic_fish_kg",
    "sea_fish_for_fishmeal": "firm_seafish_sea_fish_for_fishmeal_kg",
    "sea_fishmeal": "firm_seafish_sea_fishmeal_kg",
}


class firm_seafish_levy(Variable):
    value_type = float
    entity = Firm
    label = "Seafish levy"
    documentation = (
        "Seafish levy the firm pays (Sea Fish Industry Authority (Levy) "
        "Regulations 1995 as amended by the Sea Fish Industry Authority (Levy) "
        "(Amendment) Regulations 1998, confirmed by SI 1999/837): the "
        "firm-supplied quantity in each category times the rate in the "
        "regulations: sea fish at the general rate 0.9030p per kg; cockles or "
        "mussels 0.2580p per kg; whelks 0.4515p per kg; pelagic fish 0.2580p "
        "per kg; sea fish for fishmeal 0.0350p per kg; sea fishmeal 0.1750p per "
        "kg. Who pays: the first-hand buyer of sea fish, shellfish, sea fish "
        "products and fishmeal in the UK, including from foreign suppliers. "
        "Salmon, migratory trout and freshwater fish are exempt. Not modelled: "
        "the rates on processed sea fish products (fillets, headless and "
        "gutted, smoked, salted and cured, other products), which are multiples "
        "of the rates above (for example skinless fillets 2.2575p per kg). The "
        "rates are set in the confirmed regulations, so they are coded as "
        "parameters."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1999/837/made",
        "https://seafish.org/about-us/the-seafish-levy/information-for-seafish-levy-payers",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.seafish.levy_rate
        total = 0
        for category, quantity in QUANTITIES.items():
            total = total + max_(firm(quantity, period), 0) * rate[category]
        return total
