"""Child Benefit charge saved by a younger partner's net pay contribution."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("joint, charge_saved", [(False, 351), (True, 1_406)])
def test_younger_partner_saves_the_charge_with_net_pay(joint, charge_saved):
    # FA 2004 s. 193A. Relief at source gives £12,000 plus 20% of £14,730.
    # Net pay saves £13,432 of ordinary tax and the charge on £65,000
    # (25% of £1,406) or £85,000 jointly (100%). After relief even the
    # joint income is only £25,000.
    people = {
        "older": {"age": {2026: 50}, "employment_income": {2026: 20_000}},
        "younger": {
            "age": {2026: 29},
            "employment_income": {2026: 65_000},
            "employee_pension_contributions": {2026: 60_000},
        },
        "child": {"age": {2026: 5}},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        },
        reform={"gov.contrib.conservatives.cb_hitc_household": {"2026": joint}},
    )
    assert sim.calculate("low_earners_pension_payment", 2026) == pytest.approx(
        [0, 14_946 - 13_432 - charge_saved, 0], abs=0.01
    )
