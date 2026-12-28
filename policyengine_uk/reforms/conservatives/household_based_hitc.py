from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.reform_roles import entered, reform_roles
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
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
        return person.benunit.sum(
            where(adults, person("adjusted_net_income", period), 0)
        )


class CB_HITC(Variable):
    value_type = float
    entity = Person
    label = "Household High Income Child Benefit Charge"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The proposed joint charge uses the claimant and partner, or all "
        "members who are not dependent children if the family supplied no "
        "roles. A child or young person the family can claim Child Benefit "
        "for counts only if entered as the claimant or partner. The highest "
        "earner among those counted pays the charge."
    )

    def formula(person, period, parameters):
        CB_received = person.benunit("child_benefit", period)
        hitc = parameters(period).gov.hmrc.income_tax.charges.CB_HITC
        personal_income = person("adjusted_net_income", period)
        adults = charge_members(person, period, parameters)
        income = person("child_benefit_charge_income", period)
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
        self.update_variable(child_benefit_charge_income)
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
                ("CB_HITC", "child_benefit_charge_income"),
                active,
            )

    return reform
