from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_scotland_day_nursery_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish day nursery relief of the firm"
    documentation = (
        "Day nursery relief in Scotland: 100% for occupied premises used "
        "wholly or mainly as a day nursery (firm_is_day_nursery), with no "
        "expiry date; encoded from 2026-27. It takes all that is left of the "
        "bill after the earlier reliefs. The subsidy control limits (SSI "
        "2023 restriction of relief regulations) are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/65",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.scotland.day_nursery
        facts = characteristics(firm, period)
        eligible = (
            p.in_effect
            & facts.scotland
            & facts.occupied
            & firm("firm_is_day_nursery", period)
        )
        bill = bill_left_before(firm, period, "firm_scotland_day_nursery_rates_relief")
        return where(eligible, bill, 0)
