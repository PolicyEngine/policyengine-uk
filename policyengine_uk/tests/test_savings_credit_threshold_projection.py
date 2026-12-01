import pytest
from policyengine_core.periods import instant

from policyengine_uk import Simulation, system
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.dwp.pension_credit.savings_credit.create_savings_credit_threshold import (
    project_maximum_savings_credit,
    round_currency,
    savings_credit_threshold,
)
from policyengine_uk.parameters.gov.dwp.pension_credit.pension_age_projection_base import (
    projection_base_year,
)
from policyengine_uk.tax_benefit_system import (
    CountryTaxBenefitSystem,
    process_parameter_tree,
)


PENSIONER = {
    "people": {"person": {"age": {2027: 70}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}


def _parameters():
    return system.parameters


def _raw_parameters():
    tax_benefit_system = CountryTaxBenefitSystem()
    tax_benefit_system.reset_parameters()
    return tax_benefit_system.parameters


@pytest.mark.parametrize(
    ("relationship", "previous", "announced"),
    [
        ("SINGLE", (208.07, 17.96), (216.32, 18.59)),
        ("COUPLE", (329.75, 20.10), (342.74, 20.80)),
    ],
)
def test_announced_2027_rates_start_on_12_april(relationship, previous, announced):
    tax_benefit_system = CountryTaxBenefitSystem()
    timelines = tax_benefit_system.projected_timelines
    for name, old, new in zip(("threshold", "maximum"), previous, announced):
        path = f"gov.dwp.pension_credit.savings_credit.{name}.{relationship}"
        timeline = timelines[path]
        preceding = next(
            entry for entry in timeline if entry.instant_str <= "2027-04-11"
        )
        published = next(
            entry for entry in timeline if entry.instant_str <= "2027-04-12"
        )
        assert preceding.value == old
        assert published.value == new
        assert published.instant_str == "2027-04-12"
        assert published.metadata["announced"] is True
        assert any(
            "proposed-benefit-and-pension-rates-2027" in ref["href"]
            for ref in published.metadata["reference"]
        )
        assert tax_benefit_system.parameters.get_child(path)("2027-04-30") == new


def test_bounded_reform_restores_the_announced_threshold_and_its_reference():
    path = "gov.dwp.pension_credit.savings_credit.threshold.SINGLE"
    simulation = Simulation(
        situation=PENSIONER,
        reform={path: {"2027-04-12.2027-06-05": 200}},
    )
    timeline = simulation.tax_benefit_system.projected_timelines[path]
    changed = next(entry for entry in timeline if entry.instant_str <= "2027-06-05")
    resumed = next(entry for entry in timeline if entry.instant_str <= "2027-06-06")
    assert changed.value == 200
    assert resumed.value == 216.32
    assert resumed.instant_str == "2027-06-06"
    assert resumed.metadata["announced"] is True
    assert any(
        "proposed-benefit-and-pension-rates-2027" in ref["href"]
        for ref in resumed.metadata["reference"]
    )


def test_projected_thresholds_preserve_the_maximum_in_every_forecast_year():
    parameters = _parameters()
    savings_credit = parameters.gov.dwp.pension_credit.savings_credit
    guarantee = parameters.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee
    cpi = parameters.gov.economic_assumptions.indices.september_cpi_uprating

    for relationship in ("SINGLE", "COUPLE"):
        guarantee_parameter = getattr(guarantee, relationship)
        threshold_parameter = getattr(savings_credit.threshold, relationship)
        maximum = float(getattr(savings_credit.maximum, relationship)("2027-04-30"))
        for year in range(2028, 2040):
            maximum = project_maximum_savings_credit(
                maximum,
                float(cpi(f"{year}-04-01")) / float(cpi(f"{year - 1}-04-01")) - 1,
            )
            phase_in_rate = float(savings_credit.rate.phase_in(f"{year}-04-01"))
            actual = phase_in_rate * (
                float(guarantee_parameter(f"{year}-04-01"))
                - float(threshold_parameter(f"{year}-04-01"))
            )
            assert actual == pytest.approx(maximum), (relationship, year)


def test_projection_floors_cpi_and_validates_the_phase_in_rate():
    assert project_maximum_savings_credit(17.96, -0.02) == 17.96
    assert savings_credit_threshold(238, 17.96, 0.6) == pytest.approx(208.0666666667)
    with pytest.raises(ValueError, match="must be positive"):
        savings_credit_threshold(238, 17.96, 0)


@pytest.mark.parametrize(
    ("relationship", "reformed_value"),
    [("SINGLE", 100), ("COUPLE", 200)],
)
def test_preprocessing_threshold_reform_is_not_replaced_by_projection(
    relationship,
    reformed_value,
):
    """Generated indices must not overwrite scenario parameter changes."""
    path = f"gov.dwp.pension_credit.savings_credit.threshold.{relationship}"
    simulation = Simulation(
        situation=PENSIONER,
        scenario=Scenario(
            parameter_changes={path: {"2027": reformed_value}},
            applied_before_data_load=True,
        ),
    )
    threshold = simulation.tax_benefit_system.parameters.get_child(path)

    assert threshold("2027-06-01") == reformed_value


def test_postprocessing_threshold_reform_is_not_replaced_by_projection():
    """The direct reform interface must preserve its explicit value too."""
    path = "gov.dwp.pension_credit.savings_credit.threshold.SINGLE"
    simulation = Simulation(
        situation=PENSIONER,
        reform={path: {"2027": 100}},
    )
    threshold = simulation.tax_benefit_system.parameters.get_child(path)

    assert threshold("2027-06-01") == 100


# A next year's rates update, entered for every parameter the pension-age
# projections start from (illustrative amounts, not enacted rates).
NEXT_YEAR_RATES = {
    "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": 250,
    "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.COUPLE": 380,
    "gov.dwp.pension_credit.savings_credit.threshold.SINGLE": 220,
    "gov.dwp.pension_credit.savings_credit.threshold.COUPLE": 350,
    "gov.dwp.housing_benefit.allowances.single.aged": 270,
    "gov.dwp.housing_benefit.allowances.lone_parent.aged": 270,
    "gov.dwp.housing_benefit.allowances.couple.aged": 405,
}


def _system_with_rates(rates, year=2027):
    """Process an edited raw YAML fixture, rather than a runtime modifier."""
    tax_benefit_system = CountryTaxBenefitSystem()
    tax_benefit_system.reset_parameters()
    for path, value in rates.items():
        tax_benefit_system.parameters.get_child(path).update(
            start=instant(f"{year}-04-01"), stop=None, value=value
        )
    raw = tax_benefit_system.parameters
    # Later reforms of this fixture must retain its complete enacted base.
    tax_benefit_system._enacted_parameters = raw.clone()
    tax_benefit_system._raw_parameters = raw.clone()
    (
        tax_benefit_system.parameters,
        tax_benefit_system._projected_timelines,
    ) = process_parameter_tree(raw)
    return tax_benefit_system


def test_projection_base_year_is_the_last_enacted_year():
    assert projection_base_year(_raw_parameters()) == 2026


def test_next_year_rates_move_the_projection_base():
    """Once 2027-28 rates are entered, the projections start from them: the
    maximum Savings Credit follows CPI from the enacted 2027 maximum, and each
    entered value is exact and anchors later years."""
    parameters = _system_with_rates(NEXT_YEAR_RATES).parameters
    savings_credit = parameters.gov.dwp.pension_credit.savings_credit
    guarantee = parameters.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee
    cpi = parameters.gov.economic_assumptions.indices.september_cpi_uprating
    for path, value in NEXT_YEAR_RATES.items():
        assert parameters.get_child(path)("2027-06-01") == value, path

    for relationship, maximum in (("SINGLE", 18.0), ("COUPLE", 18.0)):
        # 0.6 x (250 - 220) and 0.6 x (380 - 350).
        threshold = getattr(savings_credit.threshold, relationship)
        index = getattr(savings_credit.threshold_uprating, relationship)
        assert index("2027-04-30") == 1
        projected_maximum = maximum * (
            1 + max(float(cpi("2028-04-01")) / float(cpi("2027-04-01")) - 1, 0)
        )
        phase_in = float(savings_credit.rate.phase_in("2028-04-30"))
        assert phase_in * (
            float(getattr(guarantee, relationship)("2028-04-30"))
            - float(threshold("2028-04-30"))
        ) == pytest.approx(projected_maximum)
    protected = (
        parameters.gov.dwp.housing_benefit.allowances.protected_pension_age_uprating
    )
    for name in ("single", "lone_parent", "couple"):
        assert getattr(protected, name)("2027-04-30") == 1


@pytest.mark.parametrize(
    "path",
    [
        "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE",
        "gov.dwp.pension_credit.savings_credit.threshold.SINGLE",
        "gov.dwp.housing_benefit.allowances.lone_parent.aged",
    ],
)
def test_rates_update_that_misses_a_parameter_raises(path):
    """A 2027 rate for some of the base parameters and not others would build
    the indices from a projected amount, so the update must be completed."""
    with pytest.raises(ValueError, match="enacted to the same year"):
        _system_with_rates({path: NEXT_YEAR_RATES[path]})


@pytest.mark.parametrize("relationship", ["SINGLE", "COUPLE"])
def test_threshold_uses_generated_index_through_standard_uprating(relationship):
    savings_credit = _parameters().gov.dwp.pension_credit.savings_credit
    threshold = getattr(savings_credit.threshold, relationship)

    assert threshold.metadata["uprating"] == (
        f"gov.dwp.pension_credit.savings_credit.threshold_uprating.{relationship}"
    )


def test_zero_phase_in_carries_forward_the_announced_threshold():
    simulation = Simulation(
        situation=PENSIONER,
        reform={"gov.dwp.pension_credit.savings_credit.rate.phase_in": {"2028": 0}},
    )
    threshold = simulation.tax_benefit_system.parameters.get_child(
        "gov.dwp.pension_credit.savings_credit.threshold.SINGLE"
    )
    assert threshold("2028-04-30") == pytest.approx(216.32, rel=0, abs=1e-10)


def test_projected_timeline_citations_are_independent():
    system = CountryTaxBenefitSystem()
    path = "gov.dwp.pension_credit.savings_credit.threshold.SINGLE"

    def reference():
        entry = next(
            entry
            for entry in system.projected_timelines[path]
            if entry.instant_str == "2027-04-12"
        )
        return entry.metadata["reference"][0]

    original = reference()["href"]
    mutated = reference()
    try:
        mutated["href"] = "https://example.org/"
        assert reference()["href"] == original
    finally:
        mutated["href"] = original


def test_announced_threshold_uses_the_annual_guarantee_observation():
    base = "gov.dwp.pension_credit"
    simulation = Simulation(
        situation=PENSIONER,
        reform={
            f"{base}.guarantee_credit.minimum_guarantee.SINGLE": {
                "2027-04-12.2027-04-20": 300
            }
        },
    )
    timelines = simulation.tax_benefit_system.projected_timelines
    guarantee = timelines[f"{base}.guarantee_credit.minimum_guarantee.SINGLE"]
    threshold = timelines[f"{base}.savings_credit.threshold.SINGLE"]
    assert (
        next(entry.value for entry in guarantee if entry.instant_str <= "2027-04-12")
        == 300
    )
    assert (
        next(entry.value for entry in threshold if entry.instant_str <= "2027-04-12")
        == 216.32
    )
    assert (
        next(entry.value for entry in threshold if entry.instant_str <= "2027-04-20")
        == 216.32
    )
