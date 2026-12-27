from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    england_small_business_share,
    property_values,
    total_over_properties,
)


class firm_small_business_rate_relief(Variable):
    value_type = float
    entity = Firm
    label = "Small business rate relief of the firm"
    documentation = (
        "Small business rate relief in England. Sch 4ZA para 4(1) to the "
        "Local Government Finance Act 1988 divides the gross bill by E. Up to "
        "the full relief threshold (£12,000) the model gives 100% relief "
        "(the law sets E at 5,000,000, which leaves a bill of gross / "
        "5,000,000, under a penny a year). Above it and up to the taper end "
        "(£15,000), E = 3,000 / (rateable value - 12,000), rounded to three "
        "decimal places (SI 2023/1250 reg 3), and relief is gross - gross / "
        "E. The rounding withholds all relief just below the taper end (E "
        "rounds to 1.000 at £14,999). From 2027-28 to 2028-29 qualifying "
        "retail, hospitality and leisure properties use £18,000 and £21,000, "
        "with E = 3,000 / (rateable value - 18,000) assumed until the "
        "amending regulations are made. The gross bill is the one after the "
        "transitional cap. Only for occupied property, and not for a charity, "
        "which gets charitable relief instead. A firm with several properties "
        "gets relief on its largest one only, if each other property is at or "
        "below £2,899 and all of them together at or below £19,999 (£27,999 "
        "in London; £29,999 everywhere in 2027-28 and 2028-29, announced). "
        "This needs firm_largest_property_rateable_value; without it, a firm "
        "with several properties gets none. Not modelled: the grace period "
        "after taking on a second property, so relief is understated for "
        "growing firms, and the exclusion of vape shops."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/uksi/2023/1250/regulation/3",
        "https://www.gov.uk/apply-for-business-rate-relief/small-business-rate-relief",
    ]
    defined_for = "firm_property_occupied"

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        share = england_small_business_share(
            rates, facts, values, firm("firm_rateable_value", period)
        )
        bills = bills_before_other_reliefs(firm, period, parameters)
        return total_over_properties(facts, bills * share)
