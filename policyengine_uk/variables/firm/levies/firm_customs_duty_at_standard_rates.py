from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_customs_duty_at_standard_rates(Variable):
    value_type = float
    entity = Firm
    label = "Customs duty the firm paid at standard tariff rates"
    documentation = (
        "Import duty the firm paid or deferred in the year on goods it "
        "declared for release to free circulation, as the person liable "
        "(Taxation (Cross-border Trade) Act 2018 ss.1, 4 and 6), on the "
        "goods charged at the rate of the customs tariff in a standard case "
        "(s.8(8)): with no preferential rate under a trade agreement or "
        "given unilaterally (ss.9, 10), no quota (s.11), no tariff "
        "suspension (s.12), no trade remedy or other additional duty "
        "(ss.13 to 15) and no lower rate for authorised use or temporary "
        "admission (s.19(4)). Duty on all other goods goes in "
        "firm_customs_duty_at_other_rates. This is an amount supplied by "
        "the firm from its own customs records, not a calculation from the "
        "tariff, which the model does not hold. Leave out import VAT, which "
        "firm VAT covers, and goods in storage, transit or inward "
        "processing until they are released to free circulation. The Act "
        "charges import duty from 31 December 2020. Negative values are "
        "treated as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2018/22/section/1",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/4",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/6",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/8",
    )
