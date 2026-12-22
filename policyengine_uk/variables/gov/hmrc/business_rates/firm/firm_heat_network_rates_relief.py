from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_heat_network_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Heat networks rate relief of the firm"
    documentation = (
        "Heat networks rate relief in England (LGFA 1988 Schedule 4ZA "
        "paragraph 6): a full relief, so no rates, for occupied property "
        "wholly or mainly used for a heat network supplied from a low-carbon "
        "source (firm_is_low_carbon_heat_network), from 1 April 2024 to 31 "
        "March 2035. Under paragraph 9 its calculation replaces charitable "
        "and small business relief; the model gives those first and this "
        "relief takes all that is left, so the bill is nil either way but "
        "the split between reliefs differs from the law. The discretionary "
        "relief of 2022-23 and 2023-24 is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/uksi/2023/1247/made",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.reliefs.heat_network
        facts = characteristics(firm, period)
        eligible = (
            p.in_effect
            & facts.england
            & facts.occupied
            & firm("firm_is_low_carbon_heat_network", period)
        )
        bill = bill_left_before(firm, period, "firm_heat_network_rates_relief")
        return where(eligible, bill, 0)
