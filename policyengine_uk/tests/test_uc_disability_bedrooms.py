import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.system import system


class adp_daily_living(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR


class has_middle_or_higher_cdp_care_award(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR


class ScottishAwardInputs(Reform):
    def apply(self):
        # The review base predates the Scottish Budget award variables.
        # Inject the award amounts on that base and use the native model
        # when those variables are present.
        for variable in (adp_daily_living, has_middle_or_higher_cdp_care_award):
            if variable.__name__ not in self.variables:
                self.add_variable(variable)


def test_scottish_disability_awards_qualify_for_uc_housing_rules():
    year = 2026
    cannot_share = "cannot_reasonably_share_bedroom_due_to_disability"
    people = {
        "renter": {"age": 30, cannot_share: True},
        "partner": {"age": 31},
        "parent": {"age": 30},
        "first": {"age": 8, cannot_share: True},
        "second": {"age": 6, cannot_share: True},
        "young_renter": {"age": 17, "is_uc_single_or_joint_claimant": True},
    }
    if "adp_daily_living_category" in system.variables:
        people["renter"]["adp_daily_living_category"] = "STANDARD"
    else:
        people["renter"]["adp_daily_living"] = 4000
    for child in ("first", "second", "young_renter"):
        if "cdp_care_category" in system.variables:
            people[child]["cdp_care_category"] = "MIDDLE"
        else:
            people[child]["has_middle_or_higher_cdp_care_award"] = True

    members_by_home = {
        "joint": ["renter", "partner"],
        "family": ["parent", "first", "second"],
        "young": ["young_renter"],
    }
    situation = {
        "people": {
            name: {variable: {year: value} for variable, value in inputs.items()}
            for name, inputs in people.items()
        },
        "benunits": {
            name: {
                "members": members,
                "is_couple": {year: name == "joint"},
                "uc_LHA_cap": {year: 6000},
                "uc_non_dep_deductions": {year: 0},
                "uc_non_dep_receives_pension_credit": {year: False},
            }
            for name, members in members_by_home.items()
        },
        "households": {
            name: {
                "members": members,
                "country": {year: "SCOTLAND"},
                "rent": {year: 6000},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "num_bedrooms": {year: bedrooms},
            }
            for (name, members), bedrooms in zip(
                members_by_home.items(), (2, 3, 1), strict=True
            )
        },
    }
    sim = Simulation(situation=situation, reform=ScottishAwardInputs)
    np.testing.assert_array_equal(
        sim.calculate("LHA_allowed_bedrooms", year), [2, 3, 1]
    )
    np.testing.assert_allclose(
        sim.calculate("uc_housing_costs_element", year), [6000, 6000, 6000]
    )
    np.testing.assert_array_equal(
        sim.calculate("uc_non_dep_deductions_renter_exempt", year), [True, False, True]
    )
    np.testing.assert_array_equal(
        sim.calculate("uc_non_dep_deduction_exempt", year),
        [True, False, False, False, False, False],
    )
