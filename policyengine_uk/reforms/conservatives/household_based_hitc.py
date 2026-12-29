from policyengine_uk.model_api import *
from policyengine_uk.utils.reform_roles import entered, reform_roles
from policyengine_uk.utils.child_benefit import charge_income, charge_payer
from policyengine_uk.variables.gov.hmrc.income_tax.charges.child_benefit_hitc import (
    CB_HITC,
)


def charge_members(person, period, parameters):
    """The people whose income the joint charge counts.

    They are the claimant and partner where a family entered them
    (`is_claimant_or_partner`), and otherwise everyone who is not a dependent
    child. A child or qualifying young person whom the family can claim Child
    Benefit for (`is_child_or_qualifying_young_person_for_child_benefit`) is
    such a child, for example a pupil of 18 with a parent of 45. A grown child
    of 20 or more counts. A false entry for the whole family counts as none,
    because saving and reloading fills blanks with false.
    """
    members = ~person("is_hbai_dependent_child", period)
    if not entered(person, "is_hbai_dependent_child", period):
        # Without that entry, a partner aged 16 to 19 can be taken for a
        # child. Someone too close in age to be the eldest adult's child is
        # counted.
        p = parameters(period).household.demographic
        age = person("age", period)
        eldest = person.benunit.max(where(members, age, 0))
        gap = p.benefit_unit.presumed_child.minimum_age_gap
        members = members | (
            (age >= p.hbai.dependent_child.age_limit) & (eldest - age < gap)
        )
    own_child = person("is_child_or_qualifying_young_person_for_child_benefit", period)
    if entered(person, "is_claimant_or_partner", period):
        # Another family's entry fills this family's blanks with false, and
        # then the model takes a young partner in education for a child.
        couple, _ = reform_roles(person, period)
        own_child = own_child & ~couple
    members = members & ~own_child
    if entered(person, "is_claimant_or_partner", period):
        marked = person("is_claimant_or_partner", period)
        members = where(person.benunit.any(marked), marked, members)
    return members


class child_benefit_charge_income(Variable):
    value_type = float
    entity = Person
    label = "Income the High Income Child Benefit Charge is based on"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/part/10/chapter/8"
    unit = GBP

    def formula(person, period, parameters):
        adults = charge_members(person, period, parameters)
        return charge_income(person, period, parameters, adults)


class is_liable_for_child_benefit_charge(Variable):
    value_type = bool
    entity = Person
    label = "Person liable for the joint Child Benefit charge"
    definition_period = YEAR

    def formula(person, period, parameters):
        members = charge_members(person, period, parameters)
        return charge_payer(person, period, parameters, members)


class make_cb_hitc_household_based(Variable):
    def apply(self):
        self.update_variable(child_benefit_charge_income)
        self.update_variable(is_liable_for_child_benefit_charge)
        # Restore the charge in active years even if an earlier reform removed it.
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
                self,
                make_cb_hitc_household_based,
                (
                    "CB_HITC",
                    "child_benefit_charge_income",
                    "is_liable_for_child_benefit_charge",
                ),
                active,
            )

    return reform
