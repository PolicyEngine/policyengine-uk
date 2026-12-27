from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_benefits_to_participators(Variable):
    value_type = float
    entity = Firm
    label = "Firm benefits conferred on participators under avoidance arrangements"
    documentation = (
        "Value of benefits a close company conferred in the accounting "
        "period, under tax avoidance arrangements, on a participator or an "
        "associate of one (section 464A). Leave out a benefit to the extent"
        " it already gives rise to a section 455 charge or to an income tax"
        " charge on the participator or associate (section 464A(2)). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/464A"
