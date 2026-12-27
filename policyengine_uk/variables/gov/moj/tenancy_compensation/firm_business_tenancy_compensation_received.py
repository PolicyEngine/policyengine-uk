from policyengine_uk.model_api import *


class firm_business_tenancy_compensation_received(Variable):
    value_type = float
    entity = Firm
    label = "Business tenancy compensation the firm received (memo)"
    documentation = (
        "A memo, in no total: compensation the firm received in the year as "
        "a business tenant in England and Wales when its landlord refused a "
        "new tenancy (Landlord and Tenant Act 1954 s.37). Formula: the "
        "rateable values times the rates of gov.fees.business_tenancies. "
        "The money comes from another private party; not support."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/37"

    def formula(firm, period, parameters):
        p = parameters(period).gov.fees.business_tenancies
        short = max_(
            firm("firm_business_tenancy_compensation_base_received", period), 0
        )
        long = max_(
            firm("firm_business_tenancy_compensation_base_received_14_years", period), 0
        )
        return (
            p.compensation.in_force * short * p.compensation.rate
            + p.compensation_14_years.in_force * long * p.compensation_14_years.rate
        )
