from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    characteristics,
    months_share,
)


class firm_partly_occupied_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Partly occupied property relief of the firm"
    documentation = (
        "Partly occupied property relief in England (LGFA 1988 s.44A): where "
        "the council finds part of a property unoccupied for a short time "
        "only, it may have the rateable value apportioned, and the bill is "
        "then worked out on the occupied part's share alone on days when the "
        "unoccupied part would be zero-rated if empty. The model takes that "
        "to be the empty property exemption period (3 months, 6 for "
        "qualifying industrial property, firm_is_industrial_property, and "
        "the whole year where the firm's rateable value is below the small "
        "property threshold), counted from the start of "
        "firm_partly_occupied_months; that the period starts in the year is "
        "an assumption. The relief is the bill left after the earlier "
        "reliefs times firm_partly_occupied_unoccupied_share times those "
        "months over 12. The apportionment ends at the end of the rate "
        "period (s.44A(5)), so at most 12 months count. Like improvement "
        "relief it lowers A, so in law it comes before the other reliefs; "
        "the total is the same while they are shares of the bill. The "
        "council decides whether to ask for an apportionment: give the "
        "inputs only where it has. Wales is not covered here."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/section/44A",
        "https://www.legislation.gov.uk/uksi/2008/386/regulation/4",
    )

    def formula(firm, period, parameters):
        empty = parameters(period).gov.hmrc.business_rates.reliefs.empty_property
        facts = characteristics(firm, period)
        exempt_months = where(
            facts.industrial, empty.industrial_exempt_months, empty.exempt_months
        )
        small = firm("firm_rateable_value", period) < empty.small_property_threshold
        exempt_months = where(small, 12, exempt_months)
        months = min_(
            np.clip(firm("firm_partly_occupied_months", period), 0, 12), exempt_months
        )
        share = np.clip(
            firm("firm_partly_occupied_unoccupied_share", period), 0, 1
        ) * months_share(months)
        bill = bill_left_before(firm, period, "firm_partly_occupied_rates_relief")
        return where(facts.england & facts.occupied, bill * share, 0)
