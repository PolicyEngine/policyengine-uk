from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_statutory_medicines_scheme_payment(Variable):
    value_type = float
    entity = Firm
    label = "Statutory scheme for branded medicines payment"
    documentation = (
        "Payment to the Secretary of State under the statutory scheme to "
        "control the cost of branded health service medicines (Branded "
        "Health Service Medicines (Costs) Regulations 2018, SI 2018/345, reg "
        "3 and 3A), by a manufacturer or supplier that is not in VPAG "
        "(firm_in_vpag false) and is not a small supplier (total net sales "
        "below £6m, Sch 2; tested on "
        "firm_branded_medicines_sales_for_size_test). It is the newer "
        "presentation percentage times net NHS sales of newer medicines, plus "
        "the older presentation percentage and the firm's average reg 3A "
        "additional percentage (firm-supplied, at most 25%) times net sales "
        "of older medicines. A model year is a calendar year: the "
        "percentages in force on 1 January and on 1 July are weighted by the "
        "firm's share of sales in each half "
        "(firm_nhs_sales_first_half_share). Newer: 24.3% to 30 June 2026, "
        "16.5% from 1 July 2026 and in 2027, but 8.7% from 1 July to 31 "
        "December 2026 for a supplier that paid 24.3% in the first half "
        "(reg 3(1AB)); older: 11% in 2026, 10.9% in 2027. New active "
        "substance sales are exempt. Not modelled: the other reg 3(4) "
        "exemptions (the firm supplies sales net of them), the reduced 7.8% "
        "for 2018 contracts (reg 3(5A)), the £1.5m and plasma product limits "
        "on the additional payment (reg 3(4A)), price controls, and the "
        "derivation of each presentation's price decline."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2018/345/regulation/3",
        "https://www.legislation.gov.uk/uksi/2018/345/regulation/3A",
        "https://www.legislation.gov.uk/uksi/2018/345/schedule/2",
    )

    def formula(firm, period, parameters):
        year = period.start.year
        p_h1 = parameters(f"{year}-01-01").gov.dhsc.branded_medicines.statutory
        p_h2 = parameters(f"{year}-07-01").gov.dhsc.branded_medicines.statutory
        newer = max_(firm("firm_nhs_sales_newer_medicines", period), 0)
        older = max_(firm("firm_nhs_sales_older_medicines", period), 0)
        h1 = clip(firm("firm_nhs_sales_first_half_share", period), 0, 1)
        h2 = 1 - h1

        newer_rate_h2 = p_h2.newer_rate
        if p_h2.reduced_second_half_applies:
            paid_first_half = (h1 > 0) & (newer > 0)
            newer_rate_h2 = where(
                paid_first_half, p_h2.reduced_second_half_rate, p_h2.newer_rate
            )
        newer_payment = newer * (h1 * p_h1.newer_rate + h2 * newer_rate_h2)

        top_up = clip(
            firm("firm_older_medicines_top_up_rate", period),
            0,
            p_h2.older_top_up_max_rate,
        )
        older_payment = older * (h1 * p_h1.older_rate + h2 * p_h2.older_rate + top_up)

        size = firm("firm_branded_medicines_sales_for_size_test", period)
        liable = ~firm("firm_in_vpag", period) & (size >= p_h2.small_supplier_threshold)
        return where(liable, newer_payment + older_payment, 0)
