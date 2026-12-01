import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario


YEAR = 2026
COUPLE_ALLOWANCE = "gov.dwp.universal_credit.standard_allowance.amount.COUPLE_OLD"


def mixed_age_couple(local_authority, pension_offset, allowance_change):
    allowance = system.parameters(YEAR).gov.dwp.universal_credit.standard_allowance
    monthly_rate = allowance.amount.COUPLE_OLD
    situation = {
        "people": {
            "older": {
                "age": {YEAR: 75},
                "is_household_head": {YEAR: True},
                "state_pension": {YEAR: 12 * (monthly_rate + pension_offset)},
                "council_tax_benefit_reported": {YEAR: 300},
            },
            "younger": {"age": {YEAR: 59}},
        },
        "benunits": {
            "couple": {
                "members": ["older", "younger"],
                "would_claim_uc": {YEAR: True},
                "would_claim_council_tax_reduction": {YEAR: True},
            },
        },
        "households": {
            "home": {
                "members": ["older", "younger"],
                "country": {YEAR: "ENGLAND"},
                "local_authority": {YEAR: local_authority},
                "council_tax": {YEAR: 1800},
            },
        },
    }
    reform = {
        COUPLE_ALLOWANCE: {
            f"{YEAR}-01-01.{YEAR}-12-31": monthly_rate + allowance_change,
        },
    }
    return situation, reform


@pytest.mark.parametrize(
    (
        "council,pension_offset,allowance_change,uc_awards,pensioner,"
        "supported,simulated,benefit,source_changed"
    ),
    [
        (
            "MAIDSTONE",
            10,
            30,
            (0, 240),
            (True, False),
            (True, False),
            (1800, 0),
            (1800, 0),
            True,
        ),
        (
            "MAIDSTONE",
            -10,
            -30,
            (120, 0),
            (False, True),
            (False, True),
            (0, 1800),
            (300, 300),
            True,
        ),
        (
            "NEWHAM",
            10,
            30,
            (0, 240),
            (True, False),
            (True, True),
            (1800, 0),
            (1800, 0),
            False,
        ),
    ],
    ids=["Leaves coverage", "Enters coverage", "Uses two modelled schemes"],
)
def test_council_tax_benefit_keeps_its_baseline_source(
    council,
    pension_offset,
    allowance_change,
    uc_awards,
    pensioner,
    supported,
    simulated,
    benefit,
    source_changed,
):
    situation, reform = mixed_age_couple(council, pension_offset, allowance_change)
    simulation = Simulation(situation=situation, reform=reform)
    baseline = simulation.baseline

    def compare(variable):
        return tuple(sim.calculate(variable, YEAR)[0] for sim in (baseline, simulation))

    assert compare("universal_credit") == pytest.approx(uc_awards, abs=0.01)
    assert compare("council_tax_reduction_pensioner") == pensioner
    assert compare("council_tax_reduction_scheme_supported") == supported
    assert compare("simulated_council_tax_reduction_benunit") == pytest.approx(
        simulated
    )
    assert compare("council_tax_benefit") == pytest.approx(benefit)
    assert compare("council_tax_benefit_source_changed") == (False, source_changed)

    baseline_award, reform_award = compare("council_tax_reduction")
    expected_change = simulated[1] - simulated[0] if supported[0] else 0
    assert reform_award - baseline_award == pytest.approx(expected_change)


def couple_with_non_claimant():
    situation, reform = mixed_age_couple("MAIDSTONE", 10, 30)
    situation["people"]["other"] = {
        "age": {YEAR: 30},
        "council_tax_benefit_reported": {YEAR: 150},
    }
    situation["benunits"]["other_family"] = {
        "members": ["other"],
        "would_claim_uc": {YEAR: False},
    }
    situation["households"]["home"]["members"].append("other")
    return situation, reform


def test_non_claimant_report_stays_excluded_when_the_household_leaves_coverage():
    situation, reform = couple_with_non_claimant()
    simulation = Simulation(situation=situation)
    baseline_award = simulation.calculate("council_tax_reduction", YEAR)[0]
    assert baseline_award > 0
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit_source_changed", YEAR), [False, False]
    )

    simulation.apply_reform(reform)

    np.testing.assert_array_equal(
        simulation.calculate("council_tax_reduction_claimant_benunit", YEAR),
        [True, False],
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit_source_changed", YEAR), [True, True]
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit", YEAR), [0, 0]
    )
    assert simulation.calculate("council_tax_reduction", YEAR)[0] == 0
    assert (
        simulation.baseline.calculate("council_tax_reduction", YEAR)[0]
        == baseline_award
    )


def test_a_new_claim_in_a_modelled_scheme_receives_the_simulated_award():
    situation = {
        "people": {
            "resident": {
                "age": {YEAR: 17},
                "current_education": {YEAR: "NOT_IN_EDUCATION"},
            }
        },
        "benunits": {
            "family": {
                "members": ["resident"],
                "would_claim_uc": {YEAR: False},
                "would_claim_council_tax_reduction": {YEAR: True},
            },
        },
        "households": {
            "home": {
                "members": ["resident"],
                "country": {YEAR: "WALES"},
                "local_authority": {YEAR: "CARDIFF"},
                "council_tax": {YEAR: 1800},
            },
        },
    }
    simulation = Simulation(situation=situation)
    simulation.set_input("age", YEAR, [18])
    simulation.drop_computed_arrays()

    assert simulation.calculate("current_education", YEAR)[0] == "NOT_IN_EDUCATION"

    assert simulation.baseline.calculate("council_tax_benefit", YEAR)[0] == 0
    assert simulation.calculate("council_tax_benefit", YEAR)[0] == 1800
    assert not simulation.calculate("council_tax_benefit_source_changed", YEAR)[0]


@pytest.mark.parametrize(
    "apply_with_scenario", [False, True], ids=["simulation", "scenario"]
)
def test_runtime_parameter_changes_keep_baseline_coverage(apply_with_scenario):
    situation, _ = mixed_age_couple("MAIDSTONE", 10, 30)
    simulation = Simulation(situation=situation)
    assert simulation.calculate("council_tax_benefit", YEAR)[0] == 1800

    if apply_with_scenario:
        Scenario(parameter_changes={COUPLE_ALLOWANCE: 696.97}).apply(simulation)
    else:
        simulation.apply_parameter_changes({COUPLE_ALLOWANCE: {str(YEAR): 696.97}})

    assert simulation.calculate("universal_credit", YEAR)[0] == pytest.approx(
        240, abs=0.01
    )
    assert simulation.calculate("council_tax_benefit", YEAR)[0] == 0
    assert simulation.calculate("council_tax_benefit_source_changed", YEAR)[0]
    assert simulation.baseline.calculate("council_tax_benefit", YEAR)[0] == 1800


def test_edits_to_comparison_baseline_use_its_own_coverage():
    situation, reform = mixed_age_couple("MAIDSTONE", 10, 30)
    simulation = Simulation(situation=situation, reform=reform)
    baseline = simulation.baseline
    assert baseline.calculate("council_tax_benefit", YEAR)[0] == 1800

    baseline.apply_parameter_changes({COUPLE_ALLOWANCE: {str(YEAR): 696.97}})

    assert baseline.calculate("council_tax_benefit", YEAR)[0] == 300
    assert not baseline.calculate("council_tax_benefit_source_changed", YEAR)[0]
    assert simulation.calculate("council_tax_benefit", YEAR)[0] == 300
    assert not simulation.calculate("council_tax_benefit_source_changed", YEAR)[0]


@pytest.mark.parametrize("add_family", [False, True], ids=["reorder", "add"])
def test_rebuilt_situation_matches_baseline_coverage_by_family(add_family):
    _, reform = mixed_age_couple("MAIDSTONE", 10, 30)
    situation = {"people": {}, "benunits": {}, "households": {}}

    def add_family_in_own_home(name, age, report):
        situation["people"][name] = {
            "age": {YEAR: age},
            "council_tax_benefit_reported": {YEAR: report},
            # The employer NI counterfactual requires the same people in both simulations.
            "employer_ni_fixed_employer_cost_change": {
                Simulation.default_input_period: 0,
                YEAR: 0,
            },
        }
        situation["benunits"][name] = {
            "members": [name],
            "would_claim_uc": {YEAR: False},
            "would_claim_council_tax_reduction": {YEAR: True},
        }
        situation["households"][name] = {
            "members": [name],
            "country": {YEAR: "ENGLAND"},
            "local_authority": {YEAR: "MAIDSTONE"},
            "council_tax": {YEAR: 1800},
        }

    add_family_in_own_home("old", 70, 300)
    add_family_in_own_home("young", 40, 200)
    simulation = Simulation(situation=situation, reform=reform)
    np.testing.assert_array_equal(
        simulation.baseline.calculate("council_tax_benefit", YEAR), [1800, 200]
    )

    situation["benunits"] = dict(reversed(situation["benunits"].items()))
    expected = [200, 1800]
    if add_family:
        add_family_in_own_home("new", 70, 100)
        expected.append(1800)
    simulation.build_from_situation(situation)

    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit", YEAR), expected
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit_source_changed", YEAR),
        np.zeros(len(expected), dtype=bool),
    )


@pytest.mark.parametrize("household_simulates", [False, True])
@pytest.mark.parametrize("uc_takeup", [False, True])
def test_reform_respects_explicit_household_claim_input(household_simulates, uc_takeup):
    situation, reform = couple_with_non_claimant()
    situation["benunits"]["couple"]["would_claim_uc"] = {YEAR: uc_takeup}
    situation["households"]["home"][
        "council_tax_reduction_household_has_simulated_claim"
    ] = {YEAR: household_simulates}
    simulation = Simulation(situation=situation, reform=reform)
    baseline_report = 0 if household_simulates else 150
    np.testing.assert_allclose(
        simulation.baseline.calculate("council_tax_benefit", YEAR),
        [1529.60, baseline_report],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulation.calculate("council_tax_benefit", YEAR),
        [0 if uc_takeup else 1529.60, baseline_report],
        atol=0.01,
    )
    np.testing.assert_array_equal(
        simulation.calculate("council_tax_benefit_source_changed", YEAR),
        [uc_takeup, False],
    )


@pytest.mark.parametrize(
    "income, award", [(8363.64, 0), (8311.64, 1260)], ids=["equal", "below"]
)
def test_newham_working_age_award_at_the_income_boundary(income, award):
    situation, reform = mixed_age_couple("NEWHAM", 10, 30)
    situation["people"]["older"]["state_pension"] = {YEAR: income - 240}
    situation["benunits"]["couple"]["universal_credit"] = {YEAR: 240}
    situation["households"]["home"]["savings"] = {YEAR: 0}
    simulation = Simulation(situation=situation, reform=reform)

    assert simulation.calculate("uc_unearned_income", YEAR)[0] + 240 == pytest.approx(
        income, abs=0.01
    )
    assert simulation.calculate("uc_maximum_amount", YEAR)[0] == pytest.approx(
        8363.64, abs=0.01
    )
    assert simulation.calculate("newham_council_tax_reduction", YEAR)[
        0
    ] == pytest.approx(award, abs=0.01)


def test_reports_are_not_capped_by_an_unselected_simulated_award():
    situation, reform = mixed_age_couple("MAIDSTONE", -10, -30)
    situation["people"]["joint_tenant"] = {
        "age": {YEAR: 40},
        "council_tax_benefit_reported": {YEAR: 1000},
    }
    situation["benunits"]["joint_tenant"] = {
        "members": ["joint_tenant"],
        "liable_for_share_of_household_rent": {YEAR: True},
        "would_claim_uc": {YEAR: False},
    }
    situation["benunits"]["couple"]["uc_housing_costs_element"] = {YEAR: 0}
    home = situation["households"]["home"]
    home["members"].append("joint_tenant")
    home["rent"] = {YEAR: 18000}
    home["tenure_type"] = {YEAR: "RENT_PRIVATELY"}
    simulation = Simulation(situation=situation, reform=reform)

    np.testing.assert_allclose(
        simulation.calculate("council_tax_reduction_joint_liability_share", YEAR),
        [1 / 3, 1 / 3],
    )
    np.testing.assert_allclose(
        simulation.calculate("simulated_council_tax_reduction_benunit", YEAR), [600, 0]
    )
    for side in (simulation.baseline, simulation):
        np.testing.assert_array_equal(
            side.calculate("council_tax_benefit", YEAR), [300, 1000]
        )
        np.testing.assert_array_equal(
            side.calculate("council_tax_reduction", YEAR), [1300]
        )


def test_mixed_age_fixture_uses_the_pre_april_2021_pension_age_cohort():
    situation, _ = mixed_age_couple("MAIDSTONE", 10, 30)
    simulation = Simulation(situation=situation)
    assert simulation.calculate("council_tax_reduction_applicable_amount", YEAR)[
        0
    ] == pytest.approx(19934.20, abs=0.01)
