from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import published_emissions
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.uk_totals import (
    carried_uk_emissions,
    has_carried_uk_spending,
    validate_household_weights,
)
from policyengine_uk.variables.household.consumption.carbon import (
    spending_for_weighted_emissions,
    weighted_household_emissions,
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
        "zero, a simulation built from data uses weighted footprints of "
        "households with nonzero weight. A household situation uses "
        "published sector emissions for this fallback."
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

        # Spending formulas can supply shares or change weights. Collect spending
        # before calculating even the denominator of a household's share.
        from_data = built_from_data(household.simulation)
        has_carried = has_carried_uk_spending(household, period)
        spending = None
        if from_data and not has_carried.all():
            weights = household("household_weight", period)
            validate_household_weights(weights)
            if (weights > 0).any():
                spending = spending_for_weighted_emissions(
                    household, period, parameters
                )

        shareholding = household("shareholding", period)
        has_shareholding = shareholding != 0
        if not has_shareholding.any():
            return consumer_incidence

        uses_carried = has_shareholding & has_carried
        if uses_carried.any():
            total_emissions = carried_uk_emissions(
                household, period, parameters, include=uses_carried
            )
        else:
            total_emissions = np.zeros_like(shareholding, dtype=np.float64)

        uses_fallback = has_shareholding & ~has_carried
        if uses_fallback.any():
            if from_data:
                fallback_emissions = weighted_household_emissions(
                    household,
                    period,
                    parameters,
                    household("household_weight", period),
                    spending,
                )
            else:
                fallback_emissions = published_emissions(parameters, period)
            total_emissions[uses_fallback] = fallback_emissions

        corporate_incidence = corporate_rate * total_emissions * shareholding
        return consumer_incidence + corporate_incidence
