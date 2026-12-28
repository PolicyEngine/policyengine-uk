from policyengine_uk.model_api import *


class firm_regulatory_penalties_paid(Variable):
    value_type = float
    entity = Firm
    label = "Penalties regulators set case by case the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: penalties a "
        "regulator set case by case, up to a maximum or a share of turnover, "
        "such as those for data protection, competition and consumer law, "
        "energy, telecoms, online safety and financial services, Companies "
        "House financial penalties and Central Arbitration Committee "
        "penalties. The law sets the sum case by case or only caps it, so no "
        "rate is applied and a maximum is not used. Leave out every penalty "
        "that has its own row. A term of firm_penalties_and_awards through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2018/12/section/157",
        "https://www.legislation.gov.uk/ukpga/1998/41/section/36",
        "https://www.legislation.gov.uk/ukpga/2000/8/section/206",
    )
