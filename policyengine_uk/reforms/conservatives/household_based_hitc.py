from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.reform_roles import reform_roles
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
)


class CB_HITC(Variable):
    value_type = float
    entity = Person
    label = "Child Benefit High-Income Tax Charge"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8"
    unit = GBP
    documentation = (
        "The proposed joint charge uses only the claimant and partner in "
        "the benefit unit. The higher earner of those two pays the charge."
    )

    def formula(person, period, parameters):
        CB_received = person.benunit("child_benefit", period)
        hitc = parameters(period).gov.hmrc.income_tax.charges.CB_HITC
        personal_income = person("adjusted_net_income", period)
        adults, _ = reform_roles(person, period)
        income = person.benunit.sum(where(adults, personal_income, 0))
        # Keep the ordinary tie-breaks, but rank only the liable adults.
        rank = rank_members(
            person,
            period,
            adults,
            -np.rint(personal_income.astype(np.float64) * 100),
            person("child_benefit_reported", period) <= 0,
            -person("age", period),
        )
        # The same s. 681C(3) rounding as the baseline charge, on the
        # household's combined income.
        percentage = child_benefit_charge_percentage(
            income, hitc.phase_out_start, hitc.phase_out_end
        )
        charge = round_down_to_pounds(percentage * round_down_to_pounds(CB_received))
        return where(rank == 0, charge, 0)


class make_cb_hitc_household_based(Variable):
    def apply(self):
        self.update_variable(CB_HITC)


def create_household_based_hitc_reform(parameters, period):
    if parameters(period).gov.contrib.conservatives.cb_hitc_household:
        return make_cb_hitc_household_based
    else:
        return None


def create_period_aware_household_hitc_reform(parameters, period):
    from policyengine_uk.reforms.reforms import (
        parameter_ever_true,
        apply_period_aware_reform,
    )

    path = "gov.contrib.conservatives.cb_hitc_household"
    if not parameter_ever_true(parameters, path):
        return None

    def active(root, year):
        return root(year).gov.contrib.conservatives.cb_hitc_household

    class reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self, make_cb_hitc_household_based, ("CB_HITC",), active
            )

    return reform
