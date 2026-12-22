from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    characteristics,
    months_share,
)


class firm_scotland_new_build_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish new-build relief of the firm"
    documentation = (
        "Business Growth Accelerator new-build relief in Scotland: 100% "
        "relief on a new building from its entry in the valuation roll until "
        "12 months after it is first occupied, or four years after the entry "
        "if sooner (SSI 2022/49 regs 3 to 8), from 2022-23. Occupied or not. "
        "The relief is the bill left after the earlier reliefs times "
        "firm_scotland_new_build_relief_months over 12, on all the firm's "
        "properties. The model charges an unoccupied Scottish property full "
        "rates, so the relief covers its whole bill for those months."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2022/49/made",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.hmrc.business_rates.scotland.business_growth_accelerator
        facts = characteristics(firm, period)
        share = months_share(firm("firm_scotland_new_build_relief_months", period))
        bill = bill_left_before(firm, period, "firm_scotland_new_build_rates_relief")
        return where(p.new_build_in_effect & facts.scotland, bill * share, 0)
