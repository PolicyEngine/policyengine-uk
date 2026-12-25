from policyengine_uk.model_api import *


class child_benefit_charge_income(Variable):
    value_type = float
    entity = Person
    label = "Income the High Income Child Benefit Charge is based on"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8"
    unit = GBP

    def formula(person, period, parameters):
        return person.benunit.sum(person("adjusted_net_income", period))


class make_cb_hitc_household_based(Variable):
    def apply(self):
        self.update_variable(child_benefit_charge_income)


def create_household_based_hitc_reform(parameters, period):
    """Charge on the household's income in every year where the option is on
    when the simulation is built. Otherwise the baseline variable follows the
    option year by year."""
    if parameters(period).gov.contrib.conservatives.cb_hitc_household:
        return make_cb_hitc_household_based
    else:
        return None
