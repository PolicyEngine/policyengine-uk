"""Reforms that let policy tests use an exact LBTT effective date."""

from policyengine_core.reforms import Reform

from policyengine_uk.tax_benefit_system import statutory_parameters
from policyengine_uk.variables.gov.revenue_scotland.lbtt_on_residential_property_transactions import (
    lbtt_on_residential_property_transactions as ResidentialPurchaseTax,
)


class DatedResidentialPurchase(Reform):
    """Run the residential purchase formula with the dated schedules."""

    def apply(self):
        parameters_on_date = statutory_parameters()(self.effective_date)

        class lbtt_on_residential_property_transactions(ResidentialPurchaseTax):
            def formula(household, period, parameters):
                return ResidentialPurchaseTax.formula(
                    household, period, lambda _: parameters_on_date
                )

        self.update_variable(lbtt_on_residential_property_transactions)


class PurchaseOn29June2018(DatedResidentialPurchase):
    effective_date = "2018-06-29"


class PurchaseOn30June2018(DatedResidentialPurchase):
    effective_date = "2018-06-30"


class PurchaseOn31March2021(DatedResidentialPurchase):
    effective_date = "2021-03-31"


class PurchaseOn1April2021(DatedResidentialPurchase):
    effective_date = "2021-04-01"
