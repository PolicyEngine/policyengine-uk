"""Enum positions must survive entry exactly or be refused before storage."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.enum_positions import check_positions

CMS = "child_maintenance_service_"
ROUTE = CMS + "assessed_route"
YEAR = "2026"


def homes(order=("payer", "other")):
    return {
        "people": {
            person: {
                "age": {YEAR: 40},
                CMS + "qualifying_children": {YEAR: 2},
                CMS + "relevant_other_children": {YEAR: 0},
                CMS + "shared_care_nights": {YEAR: 104},
            }
            for person in order
        },
        "benunits": {person: {"members": [person]} for person in order},
        "households": {person + " home": {"members": [person]} for person in order},
    }


@pytest.mark.parametrize("order", [("payer", "other"), ("other", "payer")])
def test_fractional_route(order):
    situation = homes(order)
    situation["people"]["payer"][ROUTE] = {YEAR: 4.5}
    with pytest.raises(ValueError, match=rf"{ROUTE}.*4\.5.*payer"):
        Simulation(situation=situation)


def test_impossible_region():
    situation = homes()
    situation["people"]["payer"].update(
        {ROUTE: {YEAR: "INCOME"}, CMS + "assessed_gross_weekly_income": {YEAR: 156}}
    )
    situation["households"]["payer home"]["region"] = {YEAR: 99}
    with pytest.raises(ValueError, match="region.*99.*payer home"):
        Simulation(situation=situation)


def test_assignment_before_narrowing():
    simulation = Simulation(situation=homes(("other", "payer")))
    for value in (-1, -0.01, 0.01, 3.99, 4.01, 4.5, 5, 65540, np.nan, np.inf, -np.inf):
        with pytest.raises(ValueError) as error:
            simulation.set_input(ROUTE, YEAR, np.array([1, value]))
        assert all(word in str(error.value) for word in (ROUTE, str(value), "payer"))
    with pytest.raises(ValueError, match="region.*65540.*payer home"):
        simulation.set_input("region", YEAR, np.array([0, 65540], dtype=np.uint64))
    with pytest.raises(ValueError, match="region.*-1.*payer home"):
        simulation.set_input("region", YEAR, np.array(["LONDON", -1], dtype=object))
    for pair in ([0, 1], [3, 4]):
        simulation.set_input(ROUTE, YEAR, np.array(pair))
        assert simulation.get_array(ROUTE, YEAR).tolist() == pair


def test_flat_situation():
    with pytest.raises(ValueError, match=f"{ROUTE}.*65540.*person 1"):
        Simulation(situation={ROUTE: {YEAR: [1, 65540]}})


def test_default_and_omitted():
    situation = homes()
    situation["people"]["payer"][ROUTE] = {YEAR: "UNREPORTED"}
    situation["households"]["payer home"]["region"] = {YEAR: "LONDON"}
    simulation = Simulation(situation=situation)
    for name, expected in (
        (ROUTE, "UNREPORTED"),
        ("region", "LONDON"),
        ("country", "ENGLAND"),
    ):
        assert simulation.calculate(name, YEAR).tolist() == [expected] * 2


def test_every_enum_length():
    simulation = Simulation(situation=homes())
    seen = set()
    for variable in system.variables.values():
        if not hasattr(variable, "possible_values"):
            continue
        size = len(variable.possible_values)
        check_positions(variable, variable.default_value.index)
        if size in seen:
            continue
        seen.add(size)
        check_positions(variable, np.arange(size, dtype=np.uint64))
        with pytest.raises(ValueError, match=rf"{variable.name}.*{size}.*other"):
            simulation.set_input(variable.name, YEAR, np.array([size - 1, size]))
    assert len(seen) > 1


def test_country_for_stored_codes():
    from policyengine_uk.variables.household.demographic.country import country
    from policyengine_uk.variables.household.demographic.geography import Region

    regions = Region.encode(np.array([*range(len(Region)), -1, 99]))
    values = country.formula(lambda name, period: regions, YEAR, None)
    assert [item.name for item in values] == (
        ["UNKNOWN"]
        + ["ENGLAND"] * 9
        + ["WALES", "SCOTLAND", "NORTHERN_IRELAND"]
        + ["UNKNOWN", "UNKNOWN"]
    )


def test_situation_bounds_and_axis():
    simulation = Simulation(situation=homes())
    for value in (-1, -0.01, 0.01, 3.99, 4.01, 4.5, 5, 65540, np.nan, np.inf, -np.inf):
        situation = homes()
        situation["people"]["other"][ROUTE] = {YEAR: value}
        with pytest.raises(ValueError) as error:
            simulation.build_from_situation(situation)
        assert all(word in str(error.value) for word in (ROUTE, str(value), "other"))
    situation = homes()
    situation["axes"] = [[{"name": ROUTE, "min": 3, "max": 4, "count": 3}]]
    with pytest.raises(ValueError, match=rf"{ROUTE}.*3\.5.*payer"):
        simulation.build_from_situation(situation)


def test_valid_positions_and_unknown():
    situation = homes()
    situation["people"]["payer"][ROUTE] = {YEAR: 3}
    situation["people"]["other"][ROUTE] = {YEAR: 4}
    situation["households"]["payer home"]["region"] = {YEAR: "UNKNOWN"}
    situation["households"]["other home"]["region"] = {YEAR: 0}
    simulation = Simulation(situation=situation)
    assert simulation.get_array(ROUTE, YEAR).tolist() == [3, 4]
    assert simulation.calculate("country", YEAR).tolist() == ["UNKNOWN", "UNKNOWN"]
    assert not simulation.calculate(CMS + "weekly_rate_available", YEAR).any()
