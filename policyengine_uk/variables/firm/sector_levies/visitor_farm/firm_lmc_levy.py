from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# category: quantity input
QUANTITIES = {
    "owner_bovine": "firm_lmc_bovine_owner_head",
    "owner_sheep": "firm_lmc_sheep_owner_head",
    "premises_bovine": "firm_lmc_bovine_premises_head",
    "premises_sheep": "firm_lmc_sheep_premises_head",
}


class firm_lmc_levy(Variable):
    value_type = float
    entity = Firm
    label = "Livestock and Meat Commission levy (Northern Ireland)"
    documentation = (
        "Livestock and Meat Commission levy (Northern Ireland) the firm pays "
        "(Livestock and Meat Commission (Levy) (No. 2) Regulations (Northern "
        "Ireland) 2003 (SR 2003/104) reg 2): the firm-supplied quantity in each "
        "category times the rate in the regulations: bovine animals as owner "
        "£1.00 per head; sheep as owner £0.20 per head; bovine animals "
        "slaughtered at the firm's premises £1.00 per head; sheep slaughtered "
        "at the firm's premises £0.10 per head. Who pays: the owner of a bovine "
        "animal or sheep that is slaughtered or sent out of Northern Ireland, "
        "and the owner or occupier of the premises where it is slaughtered. The "
        "rates are set in the regulations, so they are coded as parameters. Not "
        "modelled: the exemptions in reg 3 and the collection arrangements in "
        "reg 4."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/1/made",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.daera.livestock_and_meat_commission.levy_rate
        total = 0
        for category, quantity in QUANTITIES.items():
            total = total + max_(firm(quantity, period), 0) * rate[category]
        return total
