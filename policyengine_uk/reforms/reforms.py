from .cps import create_marriage_tax_reform
from .conservatives import create_household_based_hitc_reform
from .policyengine import (
    disable_simulated_benefits,
)
from .policyengine.adjust_budgets import adjust_budgets
from .scotland import create_scottish_child_payment_reform
from policyengine_core.model_api import *
from policyengine_core import periods


def create_structural_reforms_from_parameters(parameters, period):
    period = periods.period(period)
    reforms = []
    for created in (
        create_marriage_tax_reform(parameters, period),
        create_household_based_hitc_reform(parameters, period),
        disable_simulated_benefits(parameters, period),
        adjust_budgets(parameters, period),
        create_scottish_child_payment_reform(parameters, period),
    ):
        # create_marriage_tax_reform returns both CPS reforms, in the order
        # they apply, when both are switched on.
        if isinstance(created, tuple):
            reforms.extend(created)
        elif created is not None:
            reforms.append(created)
    reforms = tuple(reforms)

    class combined_reform(Reform):
        def apply(self):
            for reform in reforms:
                reform.apply(self)

    return combined_reform
