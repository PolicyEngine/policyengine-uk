import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize(
    "parent_welsh, child_welsh", [(None, True), (False, True), (True, False)]
)
@pytest.mark.parametrize("welsh_first", [False, True])
def test_welsh_declaration_on_a_branch(parent_welsh, child_welsh, welsh_first):
    parent = Simulation(
        situation={
            "people": {"person": {"age": {2026: 40}}},
            "benunits": {"unit": {"members": ["person"]}},
            "households": {
                "home": {"members": ["person"], "region": {2026: "SCOTLAND"}}
            },
        }
    )
    if parent_welsh is not None:
        parent.set_input("pays_welsh_income_tax", 2026, [parent_welsh])
    child = parent.get_branch("child")
    child.set_input("pays_welsh_income_tax", 2026, [child_welsh])

    flags = ["pays_scottish_income_tax", "pays_welsh_income_tax"]
    if welsh_first:
        flags.reverse()
    for simulation, welsh in [(child, child_welsh), (parent, bool(parent_welsh))]:
        result = {flag: simulation.calculate(flag, 2026)[0] for flag in flags}
        assert result == {
            "pays_scottish_income_tax": not welsh,
            "pays_welsh_income_tax": welsh,
        }


@pytest.mark.parametrize(
    "region, flag",
    [("WALES", "pays_welsh_income_tax"), ("SCOTLAND", "pays_scottish_income_tax")],
)
def test_partial_declaration_treats_omitted_status_as_false(region, flag):
    people = {
        name: {"age": {2026: 40}, "employment_income": {2026: 30_000}}
        for name in ("declared", "omitted")
    }
    people["declared"][flag] = {2026: False}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"{name}_unit": {"members": [name]} for name in people},
            "households": {"home": {"members": list(people), "region": {2026: region}}},
        },
        reform={"gov.hmrc.income_tax.rates.wales.basic": {"2026": 0.11}},
    )

    assert simulation.calculate(flag, 2026).tolist() == [False, False]
    # Both pay the UK basic rate on £30,000 less the £12,570 personal allowance.
    assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
        [3_486, 3_486], abs=0.01
    )
