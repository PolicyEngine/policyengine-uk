"""Cash awards and statutory boundaries for disability premiums and childcare."""

import pytest

from policyengine_uk import Simulation


def family(year, region, people, rent=0, **claims):
    def inputs(fields):
        return {key: {year: value} for key, value in fields.items()}

    members = {str(i): inputs(p) for i, p in enumerate(people)}
    home = dict(region=region, rent=rent, tenure_type="RENT_FROM_COUNCIL")
    return Simulation(
        situation={
            "people": members,
            "benunits": {"family": {"members": list(members), **inputs(claims)}},
            "households": {"home": {"members": list(members), **inputs(home)}},
        }
    )


@pytest.mark.parametrize(
    "components", [dict(dla_sc=1500, dla_m=-2000), dict(pip_dl=1500, pip_m=-2000)]
)
def test_component_cancellation(components):
    sim = family(2026, "LONDON", [dict(age=35), dict(age=8, **components)])
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        (424.90 + 303.94 + 164.79) * 12, abs=0.02
    )
