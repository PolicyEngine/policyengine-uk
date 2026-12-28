"""A family left out of benunit_is_rent_liable while another family has a value.

Core fills false for it. That is no declaration: the family that owes rent keeps
its support (Housing Benefit Regulations 2006 reg 8, Universal Credit Regulations
2013 reg 25). A family entered as false gets none.

Every family is without income, so the support is the whole payment. The rents
are below the lowest Local Housing Allowance of the areas used."""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation

LIABLE = "benunit_is_rent_liable"
SITE = "has_qualifying_site_or_mooring_liability"
PLACES = {
    "ENGLAND": ("LONDON", "INNER_SOUTH_EAST_LONDON"),
    "SCOTLAND": ("SCOTLAND", "GREATER_GLASGOW"),
    "WALES": ("WALES", "CARDIFF"),
    "NORTHERN_IRELAND": ("NORTHERN_IRELAND", "BELFAST"),
}


def family(age=42, liable=None, lodging=0, **facts):
    return {"age": age, "liable": liable, "lodging": lodging, "facts": facts}


def home(*families, tenure="RENT_FROM_COUNCIL", rent=2_600, country="ENGLAND"):
    return {"families": families, "tenure": tenure, "rent": rent, "country": country}


def simulate(*homes, year=2026, axes=None, **options):
    people, benunits, households = {}, {}, {}
    for h, drawn in enumerate(homes):
        members = []
        for f, given in enumerate(drawn["families"]):
            name = f"person_{h}_{f}"
            members.append(name)
            people[name] = {
                "age": {year: given["age"]},
                "state_pension": {year: 0},
                "is_household_head": {year: f == 0},
                "rent_paid_as_lodger": {year: given["lodging"]},
            }
            old = given["age"] > 70
            facts = {
                "would_claim_pc": False,
                "would_claim_uc": not old,
                "would_claim_housing_benefit": old,
                **given["facts"],
            }
            if given["liable"] is not None:
                facts[LIABLE] = given["liable"]
            benunits[f"family_{h}_{f}"] = {
                "members": [name],
                **{key: {year: value} for key, value in facts.items()},
            }
        region, brma = PLACES[drawn["country"]]
        households[f"home_{h}"] = {
            "members": members,
            "country": {year: drawn["country"]},
            "region": {year: region},
            "brma": {year: brma},
            "tenure_type": {year: drawn["tenure"]},
            "rent": {year: drawn["rent"]},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    if axes:
        situation["axes"] = axes
    return Simulation(situation=situation, **options)


def support(sim, year=2026):
    """Each family's housing support. The element counts only within an award."""
    on_uc = sim.calculate("universal_credit", year) > 0
    element = sim.calculate("uc_housing_costs_element", year) * on_uc
    return [float(x) for x in element + sim.calculate("housing_benefit", year)]


@pytest.mark.parametrize("year", [2019, 2026])
@pytest.mark.parametrize("tenure", ["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
@pytest.mark.parametrize("age", [42, 74])
def test_an_entry_in_another_home_changes_nothing(year, tenure, age):
    # Each entry stands beside homes with every other entry.
    entries = (None, True, False)
    homes = [
        home(family(age, liable), tenure=tenure, country=country)
        for country, liable in itertools.product(PLACES, entries)
    ]
    sim = simulate(*homes, year=year)
    assert support(sim, year) == [2_600, 2_600, 0] * len(PLACES)
    if age == 74:
        eligible = sim.calculate("housing_benefit_eligible", year)
        assert eligible.tolist() == [True, True, False] * len(PLACES)


@pytest.mark.parametrize("other", [None, True, False])
@pytest.mark.parametrize("age", [42, 74])
def test_the_family_left_out_keeps_its_support_beside_any_entry(other, age):
    sim = simulate(home(family(age)), home(family(age, other)))
    assert support(sim) == [2_600, 0 if other is False else 2_600]


@pytest.mark.parametrize(
    "tenant, lodger, paid",
    [
        (None, None, [5_200, 1_500]),
        (True, None, [5_200, 1_500]),
        (None, True, [5_200, 1_500]),
        (True, True, [5_200, 1_500]),
        (True, False, [5_200, 0]),
        (None, False, [5_200, 0]),
        (False, None, [0, 1_500]),
        # The tenant has the whole share of the rent, and a false doesn't count
        # for it where another family is entered as liable (#3535).
        (False, True, [5_200, 1_500]),
        (False, False, [0, 0]),
    ],
)
def test_a_council_tenant_and_a_lodger(tenant, lodger, paid):
    families = family(liable=tenant), family(liable=lodger, lodging=1_500)
    assert support(simulate(home(*families, rent=5_200))) == paid


@pytest.mark.parametrize("age, contribution", [(42, 1_158.60), (74, 1_060.80)])
@pytest.mark.parametrize(
    "first, second", list(itertools.product((None, True, False), repeat=2))
)
def test_two_owners_who_each_pay_for_the_site(age, contribution, first, second):
    # An owner entered as not liable gets nothing, and is the other's
    # non-dependant: £96.55 x 12 for Universal Credit, £20.40 x 52 for Housing
    # Benefit in 2026-27.
    facts = {SITE: True, "qualifying_site_or_mooring_provider_is_social": True}
    amounts, entries = (3_000, 2_200), (first, second)
    families = [
        family(age, liable, benunit_rent=amount, **facts)
        for liable, amount in zip(entries, amounts)
    ]
    expected = [
        0
        if entries[f] is False
        else amounts[f] - contribution * (entries[1 - f] is False)
        for f in (0, 1)
    ]
    sim = simulate(home(*families, tenure="OWNED_OUTRIGHT", rent=5_200))
    assert support(sim) == pytest.approx(expected, abs=0.01)


def test_an_owner_left_out_beside_another_home():
    owner = family(74, **{SITE: True})
    homes = [home(owner, tenure="OWNED_OUTRIGHT"), home(family(74, True))]
    assert support(simulate(*homes)) == [2_600, 2_600]


@pytest.mark.parametrize(
    "column, paid", [([True, False], [2_600, 0]), ([False, True], [0, 2_600])]
)
def test_a_column_set_later_supplies_every_family(column, paid):
    sim = simulate(home(family(42, True)), home(family(42)))
    sim.set_input(LIABLE, 2026, np.array(column))
    assert support(sim) == paid


@pytest.mark.parametrize("index", [1, -3])
def test_an_axis_supplies_its_family_wherever_it_counts_from(index):
    # Two families in two cells make four rows. The third from the end is the
    # second family of the first cell.
    axis = {"name": LIABLE, "period": "2026", "min": False, "max": True, "count": 2}
    sim = simulate(
        home(family(42)), home(family(42)), axes=[[{**axis, "index": index}]]
    )
    assert support(sim) == [2_600, 0, 2_600, 2_600]


def test_an_axis_that_counts_back_to_the_first_family():
    axis = {"name": LIABLE, "period": "2026", "min": False, "max": True, "count": 2}
    sim = simulate(home(family(42)), home(family(42)), axes=[[{**axis, "index": -4}]])
    assert support(sim) == [0, 2_600, 2_600, 2_600]


def test_an_axis_that_starts_before_the_first_cell():
    # Three families in two cells make six rows. Core starts at the first.
    axis = {"name": LIABLE, "period": "2026", "min": False, "max": True, "count": 2}
    homes = [home(family(42)) for _ in range(3)]
    sim = simulate(*homes, axes=[[{**axis, "index": -7}]])
    assert support(sim) == [0] + [2_600] * 5


@pytest.mark.parametrize("age", [42, 74])
def test_an_axis_that_supplies_only_the_last_cell(age):
    # Core sets the last of the six rows. In the other cells nobody has a value.
    point = {"name": LIABLE, "period": "2026", "min": True, "max": True, "count": 1}
    pay = {"name": "employment_income", "period": "2026", "min": 0, "max": 1}
    sim = simulate(
        home(family(age)),
        home(family(age)),
        axes=[[{**point, "index": -1}], [{**pay, "count": 3, "index": 0}]],
    )
    assert support(sim) == [2_600] * 6


def test_clones_and_branches_know_who_was_left_out():
    sim = simulate(home(family(42, False)), home(family(42)))
    clone, branch = sim.clone(), sim.get_branch("other")
    clone.set_input(LIABLE, 2026, np.array([True, False]))
    assert support(branch) == [0, 2_600]
    assert support(clone) == [2_600, 0]
    assert support(sim) == [0, 2_600]


def test_a_reform_knows_who_was_left_out():
    rise = {"gov.contrib.policyengine.economy.rent": {"2026": 0.1}}
    sim = simulate(home(family(42, False)), home(family(42)), reform=rise)
    assert support(sim) == pytest.approx([0, 2_860], abs=0.01)


def test_an_entry_counts_for_its_own_year_only():
    # Nobody has a value for 2027, so the model works out both.
    sim = simulate(home(family(42, False)), home(family(42)))
    first, second = support(sim, 2027)
    assert first == second > 0
