from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.reform_roles import entered
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
)


def charge_members(person, period):
    """Resolve roles per family, including after blank flags reload as False."""
    members = ~person("is_hbai_dependent_child", period)
    name = "is_claimant_or_partner"
    identified = person("is_parent", period)
    if entered(person, "is_benunit_head", period):
        identified = identified | person("is_benunit_head", period)
    if identified.any():
        # A different family may have supplied claimant flags, suppressing
        # the normal inference from this family's parent or head flags.
        system = person.simulation.tax_benefit_system
        infer = system.variables[name].get_formula(period)
        inferred = infer(person, period, system.parameters)
        members = where(person.benunit.any(identified), inferred, members)
    if entered(person, name, period):
        marked = person(name, period)
        members = where(person.benunit.any(marked), marked, members)
    return members


class CB_HITC(Variable):
    value_type = float
    entity = Person
    label = "Child Benefit High-Income Tax Charge"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8"
    unit = GBP
    documentation = (
        "The proposed joint charge uses the claimant and partner, or all "
        "members who are not dependent children if the family supplied no "
        "roles. The highest earner among those counted pays the charge."
    )

    def formula(person, period, parameters):
        CB_received = person.benunit("child_benefit", period)
        hitc = parameters(period).gov.hmrc.income_tax.charges.CB_HITC
        personal_income = person("adjusted_net_income", period)
        adults = charge_members(person, period)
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
