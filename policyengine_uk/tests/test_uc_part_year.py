"""UC Regulations 2013 regs 24 and 36, NI regs 25 and 38."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def additions(awards, region="LONDON", reverse=False):
    people = {
        "parent": {"age": {2026: 35}, "is_benunit_head": {2026: True}},
        "child": {"age": {2026: 9}, **{k: {2026: v} for k, v in awards.items()}},
    }
    if reverse:
        people = dict(reversed(people.items()))
    members = list(people)
    sim = Simulation(
        situation={
            "people": {**people, "other": {"age": {2026: 40}}},
            "benunits": {"a": {"members": members}, "b": {"members": ["other"]}},
            "households": {
                "a": {"members": members, "region": {2026: region}},
                "b": {"members": ["other"]},
            },
        }
    )
    child = list(sim.populations["person"].ids).index("child")
    result = []
    for name in (
        "uc_individual_disabled_child_element",
        "uc_individual_severely_disabled_child_element",
    ):
        values = sim.calculate(name, 2026)
        assert not np.delete(values, child).any()
        result.append(values[child])
    return result


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "region, component, category",
    [
        ("LONDON", "dla_sc", "HIGHER"),
        ("SCOTLAND", "cdp_care", "HIGHER"),
        ("NORTHERN_IRELAND", "pip_dl", "ENHANCED"),
        ("SCOTLAND", "adp_daily_living", "ENHANCED"),
    ],
)
def test_half_year_higher_award(region, component, category, reverse):
    # 26 weeks at £114.60 represents six months at £514.71.
    awards = {component: 2979.60, component + "_category": category}
    assert additions(awards, region, reverse) == pytest.approx(
        [0, 3088.2600], abs=0.001
    )


@pytest.mark.parametrize(
    "component, category, amount",
    [
        ("dla_sc", "MIDDLE", 1994.20),
        ("pip_dl", "STANDARD", 1994.20),
        ("cdp_care", "LOWER", 787.80),
        ("adp_daily_living", "STANDARD", 1994.20),
        ("dla_m", "HIGHER", 2080),
        ("pip_m", "STANDARD", 787.80),
        ("cdp_mobility", "LOWER", 787.80),
        ("adp_mobility", "ENHANCED", 2080),
    ],
)
def test_half_year_lower_award(component, category, amount):
    # 26 × £76.70, £30.30 or £80 gives six months at £164.79.
    awards = {component: amount, component + "_category": category}
    assert additions(awards) == pytest.approx([988.7400, 0], abs=0.001)


@pytest.mark.parametrize("months", [0, 1, 6, 11, 12, 13])
def test_duration(months):
    awards = {"dla_sc": 5959.20 * months / 12, "dla_sc_category": "HIGHER"}
    assert additions(awards) == pytest.approx(
        [0, min(months, 12) * 514.7100], abs=0.001
    )


@pytest.mark.parametrize("penny", [-0.01, 0, 0.01])
def test_limits(penny):
    for component, limit in (("dla_sc", 5439.20), ("cdp_care", 5907.20)):
        # Existing amount-only proxies, including API defaults.
        awards = {
            component: limit + penny,
            component + "_category": "NONE",
            "is_disabled_for_benefits": False,
            "is_blind": False,
        }
        expected = [1977.4800, 0] if penny < 0 else [0, 6176.5200]
        assert additions(awards) == pytest.approx(expected, abs=0.001)
    for limit in (0, 5959.20):
        awards = {"dla_sc": limit + penny, "dla_sc_category": "HIGHER"}
        share = np.clip((limit + penny) / 5959.20, 0, 1)
        assert additions(awards) == pytest.approx([0, share * 6176.5200], abs=0.001)


@pytest.mark.parametrize(
    "other, expected",
    [
        ({"is_blind": True}, [0, 6176.5200]),
        # Reg 24(2): one higher DLA month leaves 11 generic lower months,
        # or is followed by six standard or enhanced PIP months.
        ({"is_disabled_for_benefits": True}, [1812.6900, 514.7100]),
        ({"pip_dl_category": "STANDARD", "pip_dl": 1994.20}, [988.7400, 514.7100]),
        ({"pip_dl_category": "ENHANCED", "pip_dl": 2979.60}, [0, 3602.9700]),
    ],
)
def test_higher_month_with_other_entitlement(other, expected):
    awards = {"dla_sc": 496.60, "dla_sc_category": "HIGHER", **other}
    assert additions(awards) == pytest.approx(expected, abs=0.001)
