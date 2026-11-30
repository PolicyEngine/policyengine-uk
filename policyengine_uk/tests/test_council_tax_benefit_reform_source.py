import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


YEAR = 2026
COUPLE_ALLOWANCE = "gov.dwp.universal_credit.standard_allowance.amount.COUPLE_OLD"


def mixed_age_couple(local_authority, pension_offset, allowance_change):
    allowance = system.parameters(YEAR).gov.dwp.universal_credit.standard_allowance
    monthly_rate = allowance.amount.COUPLE_OLD
    situation = {
        "people": {
            "older": {
                "age": {YEAR: 70},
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
            (1800, 1260),
            (1800, 1260),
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


def test_non_claimant_report_stays_excluded_when_the_household_leaves_coverage():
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
        "people": {"resident": {"age": {YEAR: 17}}},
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

    assert simulation.baseline.calculate("council_tax_benefit", YEAR)[0] == 0
    assert simulation.calculate("council_tax_benefit", YEAR)[0] == 1800
    assert not simulation.calculate("council_tax_benefit_source_changed", YEAR)[0]
