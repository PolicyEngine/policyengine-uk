from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision, round_income_tax_amount


class child_benefit_charge_income(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Combined benefit unit income used for the High Income Child Benefit Charge"
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        return round_income_tax_amount(
            person.benunit.sum(person("adjusted_net_income", period))
        )


class make_cb_hitc_household_based(Variable):
    def apply(self):
        self.update_variable(child_benefit_charge_income)


def create_household_based_hitc_reform(parameters, period):
    if parameters(period).gov.contrib.conservatives.cb_hitc_household:
        return make_cb_hitc_household_based
    else:
        return None
