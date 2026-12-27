from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landfill_tonnes_lower_rate(Variable):
    value_type = float
    entity = Firm
    label = "Landfill tonnes at the lower rate"
    documentation = (
        "Tonnes in taxable disposals at the firm's landfill sites in the year "
        "that bear the lower rate of the landfill tax of the firm's nation "
        "(firm_region), because they qualify for it under that nation's law: UK "
        "landfill tax (qualifying material or qualifying fines, Finance Act "
        "1996 s.42(2)), Scottish landfill tax from 1 April 2015 (Landfill Tax "
        "(Scotland) Act 2014 s.13(3)) or Welsh landfill disposals tax from 1 "
        "April 2018 (Landfill Disposals Tax (Wales) Act 2017 s.14(4)-(5)). "
        "Supply tonnes taxable under that nation's law, after its exemptions, "
        "reliefs and any water discount. "
        "For UK landfill tax this leaves out exempt disposals (Finance Act "
        "1996 ss.43-45): material removed from water by dredging, "
        "naturally occurring material from mining and quarrying, qualifying "
        "material at qualifying quarries, and pet cemeteries. The announced "
        "end of the exemption for stabilisers added to dredgings is not "
        "modelled. The model has no memo line for these. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/8/section/42",
        "https://www.legislation.gov.uk/asp/2014/2/section/13",
        "https://www.legislation.gov.uk/anaw/2017/3/section/14",
        "https://www.legislation.gov.uk/ukpga/1996/8/part/III/crossheading/exemptions",
    )
