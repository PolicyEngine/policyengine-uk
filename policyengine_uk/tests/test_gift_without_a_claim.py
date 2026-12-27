"""Relief for a gift of shares needs a claim (ITA 2007 s. 431(1))."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


# 2026-27, pay of 114,000. Without relief the allowance is 12,570 - 7,000 =
# 5,570: tax 37,700 x 20% + 70,730 x 40% = 35,832. With 16,000 off, income is
# 98,000 and the allowance whole: 7,540 + 47,730 x 40% = 26,632. With 4,000 off
# it is 110,000 and the allowance 7,570: 7,540 + 64,730 x 40% = 33,432.
@pytest.mark.parametrize("claimed, tax", [(None, 26_632), (0, 35_832), (4_000, 33_432)])
def test_relief_follows_the_amount_claimed(claimed, tax):
    person = {
        "age": {2026: 45},
        "employment_income": {2026: 114_000},
        "charitable_investment_gifts": {2026: 16_000},
    }
    if claimed is not None:
        person["relievable_investment_gifts"] = {2026: claimed}
    simulation = Simulation(
        situation={
            "people": {"donor": person},
            "benunits": {"family": {"members": ["donor"]}},
            "households": {
                "home": {"members": ["donor"], "region": {2026: "NORTH_WEST"}}
            },
        }
    )
    assert simulation.calculate("income_tax", 2026)[0] == pytest.approx(tax, abs=0.01)
