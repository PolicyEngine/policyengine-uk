from policyengine_uk.model_api import *


class firm_farm_disturbance_compensation_received(Variable):
    value_type = float
    entity = Firm
    label = "Agricultural disturbance compensation the firm received (memo)"
    documentation = (
        "A memo, in no total: disturbance compensation the firm received in "
        "the year as an agricultural tenant (Agricultural Holdings Act 1986 "
        "s.60; Agricultural Holdings (Scotland) Act 1991 ss.43 and 54). "
        "Formula: the yearly rent of each kind of holding times its "
        "multiple in gov.fees.agricultural_holdings. The money comes from "
        "another private party; not support."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1986/5/section/60"

    def formula(firm, period, parameters):
        p = parameters(period).gov.fees.agricultural_holdings
        total = 0
        for key in ("basic", "additional", "basic_scotland", "additional_scotland"):
            row = getattr(p, key)
            rent = max_(firm(f"firm_farm_disturbance_rent_received_{key}", period), 0)
            total = total + row.in_force * rent * row.rate
        return total
