from policyengine_uk.model_api import *


class firm_ni_business_tenancy_compensation_received(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland business tenancy compensation the firm received (memo)"
    documentation = (
        "A memo, in no total: compensation the firm received in the year as "
        "a business tenant in Northern Ireland when its landlord refused a "
        "new tenancy (Business Tenancies (Northern Ireland) Order 1996 art "
        "23). Formula: the net annual value for each qualifying period "
        "times its multiplier in gov.fees.business_tenancies_ni. The money "
        "comes from another private party; not support."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisi/1996/725/article/23"

    def formula(firm, period, parameters):
        p = parameters(period).gov.fees.business_tenancies_ni
        total = 0
        for band in (
            "up_to_5_years",
            "5_to_10_years",
            "10_to_15_years",
            "over_15_years",
        ):
            row = getattr(p, f"compensation_{band}")
            base = max_(
                firm(
                    f"firm_ni_business_tenancy_compensation_base_received_{band}",
                    period,
                ),
                0,
            )
            total = total + row.in_force * base * row.rate
        return total
