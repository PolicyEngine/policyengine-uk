from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_transaction_tax


class firm_land_and_buildings_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = (
        "Land and Buildings Transaction Tax paid by the firm on non-residential land"
    )
    documentation = (
        "Land and Buildings Transaction Tax the firm pays as buyer or "
        "tenant on non-residential land in Scotland: the consideration other "
        "than rent (firm_non_residential_consideration) with Table B and the "
        "net present value of lease rent (firm_non_residential_lease_npv) "
        "with Table C of the Schedule to SSI 2015/126, each by slice, added "
        "together. Where the relevant rent "
        "(firm_non_residential_lease_annual_rent) reaches "
        "gov.revenue_scotland.lbtt.lease_premium_nil_band_rent_limit, the "
        "nil rate band does not apply to the consideration other than rent, "
        "which is charged from the next band (Sch 19 para 9(2) of the 2013 "
        "Act). The bands and the rent limit apply to the average of "
        "firm_n_non_residential_purchases transactions."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Land and Buildings Transaction Tax (Tax Rates and Tax Bands) (Scotland) Order 2015 Schedule",
            href="https://www.legislation.gov.uk/ssi/2015/126/schedule",
        ),
        dict(
            title="Land and Buildings Transaction Tax (Scotland) Act 2013 Sch 19 para 9",
            href="https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/9",
        ),
    ]

    def formula(firm, period, parameters):
        lbtt = parameters(period).gov.revenue_scotland.lbtt
        region = firm("firm_region", period)
        in_scotland = region == region.possible_values.SCOTLAND
        tax = firm_transaction_tax(
            firm,
            period,
            lbtt.non_residential.calc,
            lbtt.rent,
            premium_scale=lbtt.non_residential,
            premium_nil_band_rent_limit=lbtt.lease_premium_nil_band_rent_limit,
        )
        return where(in_scotland, tax, 0)
