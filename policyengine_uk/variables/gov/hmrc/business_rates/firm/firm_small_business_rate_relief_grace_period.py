from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    bills_before_other_reliefs,
    characteristics,
    england_main_property_small_business_share,
    england_small_business_share,
    months_share,
    property_values,
)


class firm_small_business_rate_relief_grace_period(Variable):
    value_type = float
    entity = Firm
    label = "Small business rate relief kept in the grace period"
    documentation = (
        "Small business rate relief in England that a firm keeps on its main "
        "property after taking on another property that would otherwise end "
        "it: for 12 months if it took the property on before 27 November "
        "2025, and 36 months if on or after that date. The firm gives the "
        "months of the year inside that period "
        "(firm_small_business_rate_relief_grace_months). Only for a firm "
        "with several properties that gives "
        "firm_largest_property_rateable_value, takes its largest property "
        "as the main one, and gets no small business rate relief under the "
        "ordinary rules (firm_small_business_rate_relief). The relief is the "
        "largest property's share on its own times its bill, scaled to what "
        "is left after the earlier reliefs, times the months over 12. It "
        "comes after the other reliefs here; while they are shares of the "
        "bill the total is the same as in law, where small business rate "
        "relief comes before the pubs relief. Only for occupied property, "
        "and not for a charity. Without the largest value no relief is "
        "given."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/apply-for-business-rate-relief/small-business-rate-relief"
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        ordinary = england_small_business_share(
            rates, facts, values, firm("firm_rateable_value", period)
        )[0]
        share = england_main_property_small_business_share(rates, facts, values)
        eligible = (
            facts.england
            & facts.occupied
            & ~facts.charity
            & facts.by_property
            & (ordinary == 0)
        )
        main_bill = bills_before_other_reliefs(firm, period, parameters)[0]
        whole_bill = firm("firm_business_rates_before_other_reliefs", period)
        left = bill_left_before(
            firm, period, "firm_small_business_rate_relief_grace_period"
        )
        scale = np.divide(
            left,
            whole_bill,
            out=np.zeros_like(left, dtype=np.float64),
            where=whole_bill > 0,
        )
        months = months_share(
            firm("firm_small_business_rate_relief_grace_months", period)
        )
        return where(eligible, share * main_bill * scale * months, 0)
