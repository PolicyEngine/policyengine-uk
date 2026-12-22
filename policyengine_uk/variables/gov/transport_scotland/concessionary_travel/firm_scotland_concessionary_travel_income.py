from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_concessionary_travel_income(Variable):
    value_type = float
    entity = Firm
    label = "Scottish concessionary travel reimbursement received by the firm"
    documentation = (
        "What Transport Scotland pays bus operators, from Exchequer funds, "
        "for journeys under the Scottish national concessionary travel "
        "schemes (older and disabled persons, and young persons aged 5 to "
        "21). The state pays the fare on the passenger's behalf, so this is "
        "revenue for a service sold, not support: it belongs in the "
        "firm_public_service_income memo, not in firm_support_received. "
        "Formula, under gov.transport_scotland.concessionary_travel: the sum "
        "of adult single fares on older and disabled journeys "
        "(firm_scotland_concessionary_older_disabled_fares) times the older "
        "and disabled rate (52.9% in 2025-26, 53% in 2026-27), plus the sum "
        "for ages 5 to 15 (firm_scotland_concessionary_young_5_to_15_fares) "
        "times 47.9% or 48.1%, plus the sum for ages 16 to 21 "
        "(firm_scotland_concessionary_young_16_to_21_fares) times 72.4% or "
        "72.5%. From 12 November 2021 to 2024-25 the young persons' rates are "
        "43.6% and 81.2%; the older and disabled rate gives 0 before "
        "2025-26 (not checked). 2027-28 on carry the 2026-27 "
        "rates forward, not a forecast, as no 2027-28 order exists yet. Not "
        "modelled: the national caps on funding (£248.2m older and disabled "
        "and £220.6m young persons in 2026-27), which apply to the scheme "
        "as a whole and not per firm. Negative inputs count as 0. The "
        "income is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2025/99/made",
        "https://www.legislation.gov.uk/ssi/2026/159/made",
        "https://www.legislation.gov.uk/ssi/2021/175/article/12",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.transport_scotland.concessionary_travel
        young = p.young_persons_reimbursement_rate
        older = max_(
            firm("firm_scotland_concessionary_older_disabled_fares", period), 0
        )
        age_5_to_15 = max_(
            firm("firm_scotland_concessionary_young_5_to_15_fares", period), 0
        )
        age_16_to_21 = max_(
            firm("firm_scotland_concessionary_young_16_to_21_fares", period), 0
        )
        return (
            older * p.older_disabled_reimbursement_rate
            + age_5_to_15 * young.age_5_to_15
            + age_16_to_21 * young.age_16_to_21
        )
