from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_reduced_rate_other_kg(Variable):
    value_type = float
    entity = Firm
    label = "Reduced-rate other taxable commodities for climate change levy, bought by the firm"
    documentation = (
        "Kilograms of other taxable commodities (coal and lignite, coke and "
        "semi-coke, and petroleum coke) in reduced-rate supplies to the firm "
        "in the year: taxable supplies to a facility covered by a climate "
        "change agreement, which bear a percentage of the main rate (Finance "
        "Act 2000 Sch. 6 para. 42(1)(ba) to (c)). For a firm with only some "
        "facilities in an agreement: leave firm_has_climate_change_agreement "
        "false, put the agreement facilities' supplies here and the rest in "
        "firm_ccl_other_kg. These supplies bear the reduced rate whatever the "
        "flag says. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
