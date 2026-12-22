from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_scotland_district_heating_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish district heating relief of the firm"
    documentation = (
        "District heating relief in Scotland, by "
        "firm_scotland_district_heating_class: 50% for occupied property "
        "used wholly or mainly for a district heating network, to 31 March "
        "2032, and 90% where at least 80% of its heat comes from renewable "
        "sources: from 1 April 2024 to 31 March 2027 in law, and to 31 "
        "March 2035 as announced in the Scottish Budget 2027-28 (not yet "
        "law). Encoded from 2024-25. "
        "It is a share of the bill left after the earlier reliefs; the order "
        "is an assumption. The subsidy control limits are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.scotland.district_heating
        facts = characteristics(firm, period)
        network = firm("firm_scotland_district_heating_class", period)
        bill = bill_left_before(
            firm, period, "firm_scotland_district_heating_rates_relief"
        )
        return where(facts.scotland & facts.occupied, bill * p.rate[network], 0)
