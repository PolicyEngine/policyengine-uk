from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.land_transaction_tax import firm_transaction_tax


class firm_land_transaction_tax(Variable):
    value_type = float
    entity = Firm
    label = "Land Transaction Tax paid by the firm on non-residential land"
    documentation = (
        "Land Transaction Tax the firm pays as buyer on non-residential "
        "land in Wales, once gov.hmrc.stamp_duty.applies_in_wales no longer "
        "holds: the consideration other than rent "
        "(firm_non_residential_consideration) with Table 3 and the net "
        "present value of lease rent (firm_non_residential_lease_npv) with "
        "Table 4 of the Schedule to SI 2018/128, each by slice, added "
        "together. The bands apply to the average of "
        "firm_n_non_residential_purchases transactions."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Land Transaction Tax (Tax Bands and Tax Rates) (Wales) Regulations 2018 Schedule",
            href="https://www.legislation.gov.uk/wsi/2018/128/schedule",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov
        ltt = p.wra.land_transaction_tax
        region = firm("firm_region", period)
        in_wales = region == region.possible_values.WALES
        liable = in_wales & (not p.hmrc.stamp_duty.applies_in_wales)
        tax = firm_transaction_tax(firm, period, ltt.non_residential.calc, ltt.rent)
        return where(liable, tax, 0)
