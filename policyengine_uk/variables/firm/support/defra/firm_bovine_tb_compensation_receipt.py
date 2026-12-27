from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bovine_tb_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bovine TB compensation received by the firm"
    documentation = (
        "Compensation for cattle compulsorily slaughtered for bovine TB in "
        "England under the Cattle Compensation (England) Order 2019, which "
        "the Animal and Plant Health Agency pays from Exchequer funds. This "
        "is an amount supplied, not a computed rule: each animal's value is "
        "the average market price for its category in the month of "
        "slaughter (or an individual valuation for some pedigree "
        "categories), across 51 categories (9 by individual valuation), "
        "published month by month, "
        "then reduced for overdue TB tests and halved for unclean or "
        "bought-in animals, so the firm supplies the total received in the "
        "year. The receipt is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2019/945"
