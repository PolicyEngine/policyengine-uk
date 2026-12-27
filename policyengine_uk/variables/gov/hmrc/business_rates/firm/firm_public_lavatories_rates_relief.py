from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_public_lavatories_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Public lavatories rate relief of the firm"
    documentation = (
        "Public lavatories rate relief in England (LGFA 1988 Schedule 4ZA "
        "paragraph 7): a full relief, so no rates, for property consisting "
        "wholly or mainly of public lavatories (firm_is_public_lavatory), "
        "from 2024-25. As with the other reliefs, only occupied property is "
        "covered. Under paragraph 9 its calculation replaces charitable and "
        "small business relief; the model gives those first and this relief "
        "takes all that is left. Earlier years (relief from 2020 under "
        "section 43) and Wales are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.reliefs.public_lavatories
        facts = characteristics(firm, period)
        eligible = (
            p.in_effect
            & facts.england
            & facts.occupied
            & firm("firm_is_public_lavatory", period)
        )
        bill = bill_left_before(firm, period, "firm_public_lavatories_rates_relief")
        return where(eligible, bill, 0)
