"""Read the colour TV licence fee on an issue date in policy tests."""

from policyengine_core.reforms import Reform

from policyengine_uk.model_api import DAY, GBP, Household, Variable


class colour_tv_licence_fee_on_date(Variable):
    label = "Colour TV licence fee on the issue date"
    value_type = float
    entity = Household
    definition_period = DAY
    unit = GBP

    def formula(household, period, parameters):
        return parameters(period).gov.dcms.bbc.tv_licence.colour


class expose_colour_tv_licence_fee(Reform):
    def apply(self):
        self.add_variable(colour_tv_licence_fee_on_date)
