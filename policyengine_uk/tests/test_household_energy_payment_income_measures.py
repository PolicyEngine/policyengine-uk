"""The Household Energy Payment in the income measures.

The £100 payment (Budget 2026, paragraph 6.24) raises household net income
and HBAI income alike: HBAI counted the 2022 Council Tax Rebate and the
Energy Bills Support Scheme, the same kind of one-off support, as
miscellaneous income (HBAI quality and methodology report FYE 2023).
"""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
WITHOUT_PAYMENT = {"gov.treasury.household_energy_payment.amount": {str(YEAR): 0}}


def situation(region, band, council_tax_reduction=None):
    household = {
        "members": ["adult"],
        "region": {YEAR: region},
        "council_tax_band": {YEAR: band},
    }
    if council_tax_reduction is not None:
        household["council_tax_reduction"] = {YEAR: council_tax_reduction}
    return {
        "people": {"adult": {"age": {YEAR: 40}, "employment_income": {YEAR: 30_000}}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": household},
    }


def measures(case_situation, reform=None):
    sim = Simulation(situation=case_situation, reform=reform)
    return {
        v: float(sim.calculate(v, YEAR)[0])
        for v in [
            "household_energy_payment",
            "household_net_income",
            "hbai_household_net_income",
        ]
    }


@pytest.mark.parametrize(
    ("region", "band", "council_tax_reduction"),
    [
        ("NORTH_WEST", "B", None),
        ("WALES", "B", None),
        ("WALES", "F", 500),
        ("SCOTLAND", "B", None),
        ("SCOTLAND", "F", 500),
    ],
)
def test_payment_raises_net_income_and_hbai_income_by_100(
    region, band, council_tax_reduction
):
    case = situation(region, band, council_tax_reduction)
    law, without = measures(case), measures(case, WITHOUT_PAYMENT)
    assert law["household_energy_payment"] == 100
    assert without["household_energy_payment"] == 0
    for income in ("household_net_income", "hbai_household_net_income"):
        assert law[income] - without[income] == pytest.approx(100, abs=0.01)


def test_welsh_in_band_calculation_skips_council_tax_reduction():
    sim = Simulation(situation=situation("WALES", "D"))
    sim.trace = True
    assert float(sim.calculate("household_energy_payment", YEAR)[0]) == 100
    traced = set()

    def walk(node):
        traced.add(node.name)
        for child in node.children:
            walk(child)

    for tree in sim.tracer.trees:
        walk(tree)
    assert "council_tax_reduction" not in traced
