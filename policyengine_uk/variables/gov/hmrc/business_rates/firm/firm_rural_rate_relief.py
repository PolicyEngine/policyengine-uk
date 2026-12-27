from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_rural_rate_relief(Variable):
    value_type = float
    entity = Firm
    label = "Rural rate relief of the firm"
    documentation = (
        "Rural rate relief, a full (100%) relief, for the only general "
        "store, food store or post office, or the only pub or petrol "
        "station, in a settlement on the council's rural settlement list "
        "(firm_rural_rate_relief_use), with rateable value at or below a "
        "limit. England (LGFA 1988 Schedule 4ZA paragraph 8, from 2024-25): "
        "£8,500, or £12,500 for a pub or petrol station (SI 2009/3176). "
        "Scotland (mandatory rural relief, from 2026-27 as encoded): £8,500, "
        "or £12,750 for a petrol station, small hotel or pub. Only for an "
        "occupied property of a firm with one property (firm_n_properties "
        "of 1), tested on firm_rateable_value. The relief takes all that is "
        "left of the bill after the earlier reliefs; in England paragraph 9 "
        "puts it in place of charitable and small business relief, so the "
        "bill is nil either way but the split between reliefs differs. Not "
        "modelled: the discretionary relief for other community uses (up to "
        "£16,500 in England, £17,000 in Scotland) and the English relief "
        "before 2024-25 (50% mandatory with a discretionary top-up)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/uksi/2009/3176/made",
        "https://www.gov.uk/apply-for-business-rate-relief/rural-rate-relief",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        use = firm("firm_rural_rate_relief_use", period)
        rateable_value = firm("firm_rateable_value", period)
        england = (
            facts.england
            & rates.reliefs.rural.in_effect
            & (rateable_value <= rates.reliefs.rural.rateable_value_limit[use])
        )
        scotland = (
            facts.scotland
            & rates.scotland.rural_relief.in_effect
            & (rateable_value <= rates.scotland.rural_relief.rateable_value_limit[use])
        )
        eligible = (
            (england | scotland)
            & facts.occupied
            & (facts.n_properties == 1)
            & (use != use.possible_values.NONE)
        )
        bill = bill_left_before(firm, period, "firm_rural_rate_relief")
        return where(eligible, bill, 0)
