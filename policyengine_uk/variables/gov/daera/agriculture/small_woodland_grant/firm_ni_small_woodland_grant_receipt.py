from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_small_woodland_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Small Woodland Grant Scheme payments received by the firm"
    documentation = (
        "Northern Ireland's Small Woodland Grant Scheme, a fixed area-based "
        "grant for new native woodland. DAERA pays it from Exchequer funds "
        "(the devolved budget). Formula, under "
        "gov.daera.agriculture.small_woodland_grant, with inputs floored at "
        "0: establishment_rate (£2,925 per ha) times establishment_share_"
        "year_1 (80%) of the first-year hectares "
        "(firm_ni_swgs_first_year_hectares), plus the rest (20%) of the "
        "establishment rate on the fifth-year hectares "
        "(firm_ni_swgs_fifth_year_hectares), plus annual_premium_rate (£469 "
        "per ha) on hectares earning the 10-year premium "
        "(firm_ni_swgs_premium_hectares). The rates are those of the round "
        "that opened on 23 November 2026, first read in model year 2027; "
        "earlier rounds' rates were not read, so the rule gives 0 before "
        "2027 (not a finding that nothing was paid). Later years carry the "
        "rates forward, not a forecast. Not modelled: the fencing grant "
        "(rate not on the page) and the 0.2 ha minimum, which an approved "
        "grant already meets. Grant-funded spending may reduce capital "
        "allowances; that is not modelled. The grant is not netted off any "
        "tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/news/minister-muir-announces-reopening-small-woodland-grant-scheme"

    def formula(firm, period, parameters):
        p = parameters(period).gov.daera.agriculture.small_woodland_grant
        first = max_(firm("firm_ni_swgs_first_year_hectares", period), 0)
        fifth = max_(firm("firm_ni_swgs_fifth_year_hectares", period), 0)
        premium = max_(firm("firm_ni_swgs_premium_hectares", period), 0)
        share = p.establishment_share_year_1
        establishment = p.establishment_rate * (share * first + (1 - share) * fifth)
        return establishment + premium * p.annual_premium_rate
