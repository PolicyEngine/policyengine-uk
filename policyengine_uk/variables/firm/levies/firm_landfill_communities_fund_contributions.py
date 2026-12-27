from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landfill_communities_fund_contributions(Variable):
    value_type = float
    entity = Firm
    label = "Landfill communities fund qualifying contributions"
    documentation = (
        "Qualifying contributions the firm, as a landfill site operator "
        "registered for UK landfill tax, makes in the year to approved "
        "environmental bodies under the landfill communities fund (The "
        "Landfill Tax Regulations 1996 regs.30-31). UK landfill tax only: "
        "leave out contributions under the Scottish landfill communities fund "
        "and the Welsh communities scheme. Supply the contributions in the "
        "contribution year from 1 April, the year the model charges. With 0, "
        "no credit is given. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1996/1527/regulation/31",
        "https://www.gov.uk/government/publications/landfill-communities-fund-value-for-2027-to-2028/landfill-communities-fund-value-2027-to-2028",
    )
