from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import published_emissions
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.uk_totals import (
    carried_uk_emissions,
    has_carried_uk_spending,
)


class carbon_tax(Variable):
    entity = Household
    label = "Carbon tax"
    documentation = (
        "A tax on the carbon in household consumption. Consumers bear "
        "consumer_incidence of it on their own emissions; the rest falls on "
        "capital, shared by shareholding over the emissions of all UK "
        "households. The corporate charge uses carried UK spending when "
        "any sector total is nonzero, even if signed totals cancel or "
        "the resulting emissions are zero. With all carried sector totals "
        "zero, it uses weighted household footprints in a simulation built "
        "from data or published sector emissions in a household situation."
    )
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(household, period, parameters):
        carbon_tax = parameters(period).gov.contrib.ubi_center.carbon_tax
        rate = carbon_tax.rate
        if rate == 0:
            return household.empty_array()

        consumer_share = carbon_tax.consumer_incidence
        consumer_rate = consumer_share * rate
        corporate_rate = (1 - consumer_share) * rate
        consumer_incidence = (
            consumer_rate * household("carbon_consumption", period)
            if consumer_rate != 0
            else household.empty_array()
        )
        if corporate_rate == 0:
            return consumer_incidence

        # Household's share of total stocks and other corporate tax exposure.
        shareholding = household("shareholding", period)
        has_shareholding = shareholding != 0
        if not has_shareholding.any():
            return consumer_incidence

        has_carried = has_carried_uk_spending(household, period)
        uses_carried = has_shareholding & has_carried
        carried_emissions = 0
        if uses_carried.any():
            carried_emissions = carried_uk_emissions(
                household, period, parameters, include=uses_carried
            )

        fallback_emissions = 0
        if (has_shareholding & ~has_carried).any():
            if built_from_data(household.simulation):
                fallback_emissions = (
                    household("carbon_consumption", period)
                    * household("household_weight", period)
                ).sum()
            else:
                fallback_emissions = published_emissions(parameters, period)

        total_emissions = where(uses_carried, carried_emissions, fallback_emissions)
        corporate_incidence = corporate_rate * total_emissions * shareholding
        return consumer_incidence + corporate_incidence
