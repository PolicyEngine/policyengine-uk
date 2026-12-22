from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_northern_ireland_district_assumed(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's Northern Ireland district rate is assumed"
    documentation = (
        "Whether the firm pays Northern Ireland rates without a district "
        "council: firm_rates_in_northern_ireland is true and "
        "firm_northern_ireland_district is UNKNOWN. Its district rate is then "
        "the simple mean of the 11 councils' non-domestic district rates for "
        "the year, not weighted by net annual value. Set the district to use "
        "the council's own rate."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/nisi/1977/2157/article/6"

    def formula(firm, period, parameters):
        district = firm("firm_northern_ireland_district", period)
        return firm("firm_rates_in_northern_ireland", period) & (
            district == district.possible_values.UNKNOWN
        )
