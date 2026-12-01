"""Tests for deterministic stochastic variables.

These tests verify that variables which previously used random() now:
1. Use default values correctly in policy calculator mode (no dataset)
2. Can be set explicitly in situations
3. Produce deterministic results
"""

import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation


class TestDefaultValues:
    """Test that stochastic variables have correct default values."""

    def test_would_claim_child_benefit_defaults_true(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_child_benefit", 2024)
        assert result[0] == True

    def test_would_claim_uc_defaults_true(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_uc", 2024)
        assert result[0] == True

    def test_would_claim_pc_defaults_true(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 70}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_pc", 2024)
        assert result[0] == True

    def test_household_owns_tv_defaults_true(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("household_owns_tv", 2024)
        assert result[0] == True

    def test_would_evade_tv_licence_fee_defaults_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_evade_tv_licence_fee", 2024)
        assert result[0] == False

    def test_is_disabled_for_benefits_defaults_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("is_disabled_for_benefits", 2024)
        assert result[0] == False

    def test_pip_categories_default_to_none(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )

        assert sim.calculate("pip", 2024)[0] == 0

    def test_pip_categories_can_be_set_directly(self):
        sim = Simulation(
            situation={
                "people": {
                    "person": {
                        "age": {2024: 30},
                        "pip_dl_category": {2024: "ENHANCED"},
                        "pip_m_category": {2024: "STANDARD"},
                    }
                },
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        pip_parameters = sim.tax_benefit_system.parameters(2024).gov.dwp.pip
        expected = (
            pip_parameters.daily_living.enhanced + pip_parameters.mobility.standard
        ) * 52

        assert sim.calculate("pip", 2024)[0] == pytest.approx(expected)

    def test_pip_reported_amounts_are_not_model_inputs(self):
        system = CountryTaxBenefitSystem()

        assert "pip_dl_reported" not in system.variables
        assert "pip_m_reported" not in system.variables

    def test_disability_categories_can_be_set_directly(self):
        sim = Simulation(
            situation={
                "people": {
                    "person": {
                        "age": {2024: 30},
                        "dla_sc_category": {2024: "MIDDLE"},
                        "dla_m_category": {2024: "HIGHER"},
                        "aa_category": {2024: "LOWER"},
                    }
                },
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        parameters = sim.tax_benefit_system.parameters(2024).gov.dwp
        expected_dla = (
            parameters.dla.self_care.middle + parameters.dla.mobility.higher
        ) * 52
        expected_aa = parameters.attendance_allowance.lower * 52

        assert sim.calculate("dla", 2024)[0] == pytest.approx(expected_dla)
        assert sim.calculate("attendance_allowance", 2024)[0] == pytest.approx(
            expected_aa
        )

    def test_disability_reported_amounts_are_not_model_inputs(self):
        system = CountryTaxBenefitSystem()

        assert "attendance_allowance_reported" not in system.variables
        assert "dla_sc_reported" not in system.variables
        assert "dla_m_reported" not in system.variables

    def test_would_claim_marriage_allowance_defaults_true(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_marriage_allowance", 2024)
        assert result[0] == True

    def test_child_benefit_opts_out_defaults_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("child_benefit_opts_out", 2024)
        assert result[0] == False


class TestExplicitOverrides:
    """Test that stochastic variables can be set explicitly."""

    def test_would_claim_child_benefit_can_be_set_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {
                    "benunit": {
                        "members": ["person"],
                        "would_claim_child_benefit": {2024: False},
                    }
                },
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_child_benefit", 2024)
        assert result[0] == False

    def test_would_claim_uc_can_be_set_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {
                    "benunit": {
                        "members": ["person"],
                        "would_claim_uc": {2024: False},
                    }
                },
                "households": {"household": {"members": ["person"]}},
            }
        )
        result = sim.calculate("would_claim_uc", 2024)
        assert result[0] == False

    def test_household_owns_tv_can_be_set_false(self):
        sim = Simulation(
            situation={
                "people": {"person": {"age": {2024: 30}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {
                    "household": {
                        "members": ["person"],
                        "household_owns_tv": {2024: False},
                    }
                },
            }
        )
        result = sim.calculate("household_owns_tv", 2024)
        assert result[0] == False


class TestDefaultDatasetUrl:
    """Test explicit handling of the default dataset URL."""

    def test_simulation_requires_explicit_default_dataset(self, monkeypatch):
        monkeypatch.delenv("POLICYENGINE_UK_DEFAULT_DATASET", raising=False)

        with pytest.raises(ValueError, match="requires an explicit dataset"):
            Simulation()

    def test_simulation_uses_opt_in_default_dataset(self, monkeypatch):
        captured = {}

        class _StopDefaultDatasetLoad(Exception):
            pass

        def fake_build_from_url(self, url):
            captured["url"] = url
            raise _StopDefaultDatasetLoad

        monkeypatch.setattr(Simulation, "build_from_url", fake_build_from_url)
        monkeypatch.setenv(
            "POLICYENGINE_UK_DEFAULT_DATASET",
            "hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5",
        )

        with pytest.raises(_StopDefaultDatasetLoad):
            Simulation()

        assert captured["url"] == (
            "hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
        )


class TestIsHigherEarner:
    """Test deterministic tie-breaking for is_higher_earner."""

    def test_higher_income_wins(self):
        """Person with higher income should be the higher earner."""
        sim = Simulation(
            situation={
                "people": {
                    "person1": {
                        "age": {2024: 30},
                        "employment_income": {2024: 60000},
                    },
                    "person2": {
                        "age": {2024: 40},
                        "employment_income": {2024: 50000},
                    },
                },
                "benunits": {"benunit": {"members": ["person1", "person2"]}},
                "households": {"household": {"members": ["person1", "person2"]}},
            }
        )
        result = sim.calculate("is_higher_earner", 2024)
        # person1 has higher income, should be True
        assert result[0] == True
        # person2 has lower income, should be False
        assert result[1] == False

    def test_equal_income_leaves_the_charge_with_the_claimant(self):
        members = ["partner", "claimant", "child"]
        sim = Simulation(
            situation={
                "people": {
                    "partner": {
                        "age": {2026: 45},
                        "is_claimant_or_partner": {2026: True},
                        "employment_income": {2026: 60_200},
                    },
                    "claimant": {
                        "age": {2026: 35},
                        "is_benunit_head": {2026: True},
                        "is_claimant_or_partner": {2026: True},
                        "employment_income": {2026: 60_200},
                    },
                    "child": {
                        "age": {2026: 12},
                        "is_claimant_or_partner": {2026: False},
                        "dividend_income": {2026: 80_000},
                    },
                },
                "benunits": {
                    "family": {
                        "members": members,
                        "child_benefit": {2026: 1_200.57},
                    }
                },
                "households": {"home": {"members": members}},
            }
        )
        assert sim.calculate("CB_HITC", 2026).tolist() == [0, 12, 0]
        assert sim.calculate("is_higher_earner", 2026).tolist() == [False, True, False]

    def test_is_deterministic(self):
        """Same inputs should always produce same outputs."""
        situation = {
            "people": {
                "person1": {
                    "age": {2024: 35},
                    "employment_income": {2024: 50000},
                },
                "person2": {
                    "age": {2024: 35},
                    "employment_income": {2024: 50000},
                },
            },
            "benunits": {"benunit": {"members": ["person1", "person2"]}},
            "households": {"household": {"members": ["person1", "person2"]}},
        }

        results = []
        for _ in range(3):
            sim = Simulation(situation=situation)
            results.append(tuple(sim.calculate("is_higher_earner", 2024)))

        # All results should be identical
        assert results[0] == results[1] == results[2]


class TestDeterminism:
    """Test that calculations are deterministic across runs."""

    def test_child_benefit_is_deterministic(self):
        """Child benefit calculation should be deterministic."""
        situation = {
            "people": {
                "adult": {"age": {2024: 30}},
                "child": {"age": {2024: 5}},
            },
            "benunits": {
                "benunit": {
                    "members": ["adult", "child"],
                    "would_claim_child_benefit": {2024: True},
                }
            },
            "households": {"household": {"members": ["adult", "child"]}},
        }

        results = []
        for _ in range(3):
            sim = Simulation(situation=situation)
            results.append(float(sim.calculate("child_benefit", 2024)[0]))

        assert results[0] == results[1] == results[2]

    def test_marriage_allowance_is_deterministic(self):
        """Marriage allowance should be deterministic."""
        situation = {
            "people": {
                "person1": {
                    "age": {2024: 35},
                    "marital_status": {2024: "MARRIED"},
                    "employment_income": {2024: 20000},
                },
                "person2": {
                    "age": {2024: 35},
                    "marital_status": {2024: "MARRIED"},
                    "employment_income": {2024: 50000},
                },
            },
            "benunits": {"benunit": {"members": ["person1", "person2"]}},
            "households": {"household": {"members": ["person1", "person2"]}},
        }

        results = []
        for _ in range(3):
            sim = Simulation(situation=situation)
            results.append(tuple(sim.calculate("marriage_allowance", 2024)))

        assert results[0] == results[1] == results[2]


class TestHeadOrdering:
    """Test deterministic ordering for household and benefit unit heads."""

    def test_oldest_person_is_head_and_gets_rent(self):
        sim = Simulation(
            situation={
                "people": {
                    "older": {"age": {2024: 40}},
                    "younger": {"age": {2024: 30}},
                },
                "benunits": {"benunit": {"members": ["older", "younger"]}},
                "households": {
                    "household": {
                        "members": ["older", "younger"],
                        "rent": {2024: 1200},
                    }
                },
            }
        )

        assert sim.calculate("is_household_head", 2024).tolist() == [True, False]
        assert sim.calculate("is_benunit_head", 2024).tolist() == [True, False]
        assert sim.calculate("personal_rent", 2024).tolist() == [1200.0, 0.0]

    def test_equal_age_ties_follow_input_order(self):
        first = Simulation(
            situation={
                "people": {
                    "alice": {"age": {2024: 40}},
                    "bob": {"age": {2024: 40}},
                },
                "benunits": {"benunit": {"members": ["alice", "bob"]}},
                "households": {"household": {"members": ["alice", "bob"]}},
            }
        )
        second = Simulation(
            situation={
                "people": {
                    "bob": {"age": {2024: 40}},
                    "alice": {"age": {2024: 40}},
                },
                "benunits": {"benunit": {"members": ["bob", "alice"]}},
                "households": {"household": {"members": ["bob", "alice"]}},
            }
        )

        assert first.calculate("is_household_head", 2024).tolist() == [True, False]
        assert second.calculate("is_household_head", 2024).tolist() == [True, False]
        assert first.calculate("adult_index", 2024).tolist() == [1, 2]
        assert second.calculate("adult_index", 2024).tolist() == [1, 2]
