"""gov.contrib.policyengine.economy.rent raises rents by a percentage, once.

The parameter had no reader, so a reform that set it changed nothing. It now
raises the household's rent and what boarders and lodgers pay the householder,
before rent is shared out and before any limit on benefits.
"""

import numpy as np
import pytest
from policyengine_core import periods
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.entities import BenUnit, Person

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
RENT = "gov.contrib.policyengine.economy.rent"
MARKET_INCOME = "gov.contrib.policyengine.economy.gdp_per_capita"
NATIONS = ["NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def simulate(homes, reform=None, year=YEAR):
    """Several homes in one simulation. A home is its people, its families
    (the names of their members, and their inputs) and its own inputs."""

    def dated(values):
        return {name: {year: value} for name, value in values.items()}

    people, benunits, households = {}, {}, {}
    for h, (members, families, inputs) in enumerate(homes):
        for name, values in members.items():
            people[f"{name}_{h}"] = dated(values)
        for f, (names, values) in enumerate(families):
            benunits[f"family_{h}_{f}"] = {
                "members": [f"{name}_{h}" for name in names],
                **dated(values),
            }
        households[f"home_{h}"] = {
            "members": [f"{name}_{h}" for name in members],
            **dated(inputs),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def change(rate, year=YEAR):
    return {RENT: {str(year): rate}}


def one_adult(age=35, person=None, family=None, **household):
    person = {"age": age, **(person or {})}
    return {"adult": person}, [(["adult"], family or {})], household


def market_renter(**household):
    return one_adult(
        **{
            "household_market_income": 30_000,
            "household_benefits": 0,
            "household_tax": 0,
            "rent": 10_000,
            **household,
        }
    )


def values(sim, variable, year=YEAR):
    return np.asarray(sim.calculate(variable, year), dtype=float)


@pytest.mark.parametrize("year", [2015, 2020, YEAR])
def test_rent_of_10000_up_ten_percent(year):
    homes = [market_renter(region=nation) for nation in NATIONS]
    before = simulate(homes, year=year)
    after = simulate(homes, change(0.1, year), year)
    # £10,000 x 1.1 = £11,000, and £30,000 - £11,000 = £19,000.
    np.testing.assert_allclose(values(before, "housing_costs", year), 10_000)
    np.testing.assert_allclose(values(after, "housing_costs", year), 11_000)
    ahc = "household_net_income_ahc"
    np.testing.assert_allclose(values(before, ahc, year), 20_000)
    np.testing.assert_allclose(values(after, ahc, year), 19_000)
    hbai = "hbai_household_net_income_ahc"
    np.testing.assert_allclose(
        values(after, hbai, year) - values(before, hbai, year), -1_000, atol=0.01
    )
    # The household's own rent, and each family's and person's part of it.
    for variable in ("personal_rent", "benunit_rent", "family_rent"):
        np.testing.assert_allclose(values(after, variable, year), 11_000)
    # The input stays as recorded.
    np.testing.assert_allclose(values(after, "rent", year), 10_000)


@pytest.mark.parametrize(
    "rate, rent", [(0, 10_000), (-0.25, 7_500), (-1, 0), (-1.5, 0), (1, 20_000)]
)
def test_other_percentages(rate, rent):
    after = simulate([market_renter()], change(rate))
    np.testing.assert_allclose(values(after, "housing_costs"), rent)
    np.testing.assert_allclose(values(after, "household_net_income_ahc"), 30_000 - rent)


def test_mortgages_water_and_homes_without_rent_do_not_change():
    owner = market_renter(
        rent=0,
        mortgage_interest_repayment=6_000,
        mortgage_capital_repayment=3_000,
        water_and_sewerage_charges=400,
        tenure_type="OWNED_WITH_MORTGAGE",
    )
    renter = market_renter(water_and_sewerage_charges=400)
    after = simulate([owner, market_renter(rent=0), renter], change(0.1))
    np.testing.assert_allclose(values(after, "housing_costs"), [9_400, 0, 11_400])
    np.testing.assert_allclose(values(after, "mortgage"), [9_000, 0, 0])


def test_the_percentage_applies_in_its_own_years():
    people, benunits, households = {}, {}, {}
    people["adult"] = {"age": {2026: 35}}
    benunits["family"] = {"members": ["adult"]}
    households["home"] = {
        "members": ["adult"],
        "rent": {2026: 10_000, 2027: 10_000, 2028: 10_000},
        "water_and_sewerage_charges": {2026: 0, 2027: 0, 2028: 0},
    }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=change(0.1, 2027),
    )
    costs = [float(sim.calculate("housing_costs", y)[0]) for y in (2026, 2027, 2028)]
    np.testing.assert_allclose(costs, [10_000, 11_000, 10_000])


def test_with_a_rise_in_market_incomes():
    # £30,000 x 1.1 - £10,000 x 1.2 = £21,000.
    renter = one_adult(
        person={"private_transfer_income": 30_000},
        household_benefits=0,
        household_tax=0,
        rent=10_000,
    )
    reform = {**change(0.2), MARKET_INCOME: {str(YEAR): 0.1}}
    after = simulate([renter], reform)
    np.testing.assert_allclose(values(after, "household_net_income_ahc"), 21_000)


def test_universal_credit_meets_a_council_tenants_rise():
    homes = [
        one_adult(
            family={"would_claim_uc": True},
            rent=6_000,
            tenure_type="RENT_FROM_COUNCIL",
            region=nation,
        )
        for nation in NATIONS
    ]
    before, after = simulate(homes), simulate(homes, change(0.1))
    element = "uc_housing_costs_element"
    np.testing.assert_allclose(values(before, element), 6_000)
    np.testing.assert_allclose(values(after, element), 6_600)
    award = values(after, "universal_credit") - values(before, "universal_credit")
    np.testing.assert_allclose(award, 600, atol=0.01)
    ahc = "hbai_household_net_income_ahc"
    np.testing.assert_allclose(values(after, ahc), values(before, ahc), atol=0.01)


def test_universal_credit_stops_at_the_local_housing_allowance():
    homes = [
        one_adult(
            family={"would_claim_uc": True},
            rent=30_000,
            tenure_type="RENT_PRIVATELY",
            region=nation,
        )
        for nation in NATIONS
    ]
    before, after = simulate(homes), simulate(homes, change(0.1))
    award = values(before, "universal_credit")
    assert (award > 0).all()
    np.testing.assert_allclose(values(after, "universal_credit"), award)
    ahc = "hbai_household_net_income_ahc"
    np.testing.assert_allclose(
        values(after, ahc) - values(before, ahc), -3_000, atol=0.01
    )


def test_housing_benefit_meets_a_pensioners_rise():
    homes = [
        one_adult(
            age=80,
            family={"would_claim_housing_benefit": True, "would_claim_pc": True},
            rent=6_000,
            tenure_type="RENT_FROM_COUNCIL",
            region=nation,
        )
        for nation in NATIONS
    ]
    before, after = simulate(homes), simulate(homes, change(0.1))
    np.testing.assert_allclose(values(before, "housing_benefit"), 6_000, atol=0.01)
    np.testing.assert_allclose(values(after, "housing_benefit"), 6_600, atol=0.01)
    ahc = "hbai_household_net_income_ahc"
    np.testing.assert_allclose(values(after, ahc), values(before, ahc), atol=0.01)


def test_the_householder_receives_what_the_lodger_pays():
    home = (
        {
            "host": {"age": 45, "is_household_head": True, "employment_income": 20_000},
            "lodger": {"age": 30, "rent_paid_as_lodger": 10_000},
        },
        [(["host"], {}), (["lodger"], {})],
        {"tenure_type": "OWNED_OUTRIGHT", "region": "NORTH_EAST"},
    )
    before, after = simulate([home]), simulate([home], change(0.1))
    np.testing.assert_allclose(values(after, "personal_rent"), [0, 11_000])
    received = "rent_from_boarders_and_lodgers"
    np.testing.assert_allclose(values(after, received), [11_000, 0])
    # £1,000 more above the £7,500 rent-a-room limit, at 20%.
    tax = values(after, "income_tax") - values(before, "income_tax")
    np.testing.assert_allclose(tax, [200, 0], atol=0.01)
    # The payment stays inside the household, which pays no rent itself.
    np.testing.assert_allclose(values(after, "rent_after_contributed_change"), 0)


def test_stamp_duty_on_a_rent():
    # A one-year grant pays 1% of (rent / 1.035 - £125,000).
    homes = [market_renter(rent=130_000, new_residential_lease_term=1)]
    duty = "sdlt_on_residential_property_rent"
    assert values(simulate(homes), duty)[0] == pytest.approx(6.04, abs=0.01)
    assert values(simulate(homes, change(0.1)), duty)[0] == pytest.approx(
        131.64, abs=0.01
    )


def shared_homes(raised, supplied_for):
    """Homes whose rents, multiplied by ``raised``, are entered for the
    household, for each person or for each family. An input entered for one
    person or family counts as entered for all in the simulation, so homes of
    different kinds need a simulation each."""

    def r(amount):
        return round(amount * raised, 2)

    head = {"age": 45, "is_household_head": True}
    council = {"tenure_type": "RENT_FROM_COUNCIL"}
    joint = {"age": 40, "is_liable_for_household_rent": True}
    commercial = {"householder_rent_agreement_type": "COMMERCIAL"}
    rents_for_each_person = [
        # Unequal rents supplied for each person, and a lodger in arrears.
        (
            {
                "host": {**head, **joint, "personal_rent": r(7_000)},
                "sharer": {**joint, "personal_rent": r(3_000)},
                "lodger": {
                    "age": 30,
                    "personal_rent": r(5_200),
                    "rent_paid_as_lodger": r(2_600),
                    "is_liable_for_household_rent": False,
                    **commercial,
                },
                "adult": {"age": 28, "is_liable_for_household_rent": False},
            },
            [(["host"], {}), (["sharer"], {}), (["lodger"], {}), (["adult"], {})],
            {"rent": r(10_000), "region": "SCOTLAND", **council},
        ),
    ]
    rents_for_each_family = [
        (
            {"host": {**head, **joint}, "sharer": {**joint, **commercial}},
            [
                (["host"], {"benunit_rent": r(4_000)}),
                (["sharer"], {"benunit_rent": r(8_000)}),
            ],
            {"rent": r(12_000), "region": "WALES", **council},
        ),
    ]
    rents_for_the_household = [
        # A second family shares the rent, and a grown-up child pays none.
        (
            {"host": head, "sharer": {"age": 40}, "child": {"age": 25}},
            [
                (["host"], {}),
                (["sharer"], {"liable_for_share_of_household_rent": True}),
                (["child"], {}),
            ],
            {"rent": r(12_000), "region": "NORTH_EAST", **council},
        ),
        # A pensioner on Housing Benefit takes a boarder, whose family claims.
        (
            {
                "host": {"age": 80, "is_household_head": True},
                "boarder": {"age": 40, "rent_paid_as_boarder": r(5_200)},
                "partner": {"age": 38},
            },
            [(["host"], {}), (["boarder", "partner"], {})],
            {"rent": r(6_000), "region": "NORTHERN_IRELAND", **council},
        ),
        # A son who pays his father without a commercial agreement.
        (
            {
                "host": head,
                "son": {
                    "age": 24,
                    "rent_paid_as_lodger": r(2_000),
                    "householder_relationship": "PARENT",
                    "householder_rent_agreement_type": "NON_COMMERCIAL",
                },
            },
            [(["host"], {}), (["son"], {})],
            {"rent": r(8_000), "region": "LONDON", "tenure_type": "RENT_PRIVATELY"},
        ),
        # A couple who own their home, and a rent below zero.
        (
            {"host": head, "partner": {"age": 45}},
            [(["host", "partner"], {})],
            {"rent": 0, "mortgage_interest_repayment": 5_000},
        ),
        one_adult(rent=r(-1_000), **council),
    ]
    return {
        "household": rents_for_the_household,
        "person": rents_for_each_person,
        "family": rents_for_each_family,
    }[supplied_for]


@pytest.mark.parametrize("supplied_for", ["household", "person", "family"])
@pytest.mark.parametrize("year", [2016, 2022, YEAR])
def test_the_percentage_equals_entering_higher_rents(year, supplied_for):
    """Raising every rent by 10% gives what entering rents 10% higher gives."""
    reformed = simulate(shared_homes(1, supplied_for), change(0.1, year), year)
    entered = simulate(shared_homes(1.1, supplied_for), year=year)
    recorded = simulate(shared_homes(1, supplied_for), year=year)
    for variable in (
        "uc_eligible_rent",
        "housing_benefit_eligible_rent",
        "housing_benefit_entitlement",
        "housing_benefit",
        "universal_credit",
        "housing_benefit_non_dep_deductions",
        "uc_non_dep_deductions",
        "council_tax_benefit",
        "income_tax",
        "housing_costs",
        "household_net_income",
        "household_net_income_ahc",
        "hbai_household_net_income_ahc",
        "benunit_is_rent_liable",
        "pays_rent_to_householder",
    ):
        np.testing.assert_allclose(
            values(reformed, variable, year),
            values(entered, variable, year),
            atol=0.02,
            err_msg=variable,
        )
    # The families with a rent of their own, and only they, see it rise.
    before = values(recorded, "uc_eligible_rent", year)
    families = {
        # The son's rent is not commercial, and the head's partner owns.
        "household": [1, 1, 0, 1, 1, 1, 0, 0, -1],
        "person": [1, 1, 1, 0],
        "family": [1, 1],
    }[supplied_for]
    np.testing.assert_array_equal(np.sign(before), families)
    np.testing.assert_allclose(
        values(reformed, "uc_eligible_rent", year), before * 1.1, atol=0.02
    )


@pytest.mark.parametrize("supplied_for", ["person", "family"])
def test_rents_supplied_to_the_penny_keep_their_split(supplied_for):
    """Three tenants owe £10,000. A tenth more is not a whole number of pence
    for each, and must not make the split look incomplete."""
    split = [5_000.01, 3_333.33, 1_666.66]
    names = ["a", "b", "c"]
    people = {
        name: {
            "age": 40,
            "is_household_head": name == "a",
            "is_liable_for_household_rent": True,
            "householder_rent_agreement_type": "COMMERCIAL",
        }
        for name in names
    }
    families = [([name], {}) for name in names]
    for (members, inputs), rent in zip(families, split):
        if supplied_for == "person":
            people[members[0]]["personal_rent"] = rent
        else:
            inputs["benunit_rent"] = rent
    home = people, families, {"rent": 10_000, "tenure_type": "RENT_FROM_COUNCIL"}
    after = simulate([home], change(0.1))
    np.testing.assert_allclose(
        values(after, "housing_benefit_eligible_rent"),
        [5_500.011, 3_666.663, 1_833.326],
        atol=0.005,
    )
    # Universal Credit shares one bill by the number of tenants.
    np.testing.assert_allclose(
        values(after, "uc_eligible_rent"), 11_000 / 3, atol=0.005
    )
    assert not values(after, "pays_rent_to_householder").any()
    # An amount supplied for a person or a family is the rent before the change.
    if supplied_for == "person":
        np.testing.assert_allclose(values(after, "personal_rent"), split)
        np.testing.assert_allclose(
            values(after, "benunit_rent"), np.multiply(split, 1.1), atol=0.005
        )


def test_unequal_rents_keep_their_parts_of_a_non_dependants_deduction():
    """Two tenants owe £3,000 and £9,000, entered for each family, and bear a
    quarter and three quarters of the deduction for an adult who lives with
    them. A percentage on both rents leaves those parts as they are."""
    tenant = {"age": 40, "is_liable_for_household_rent": True}
    home = (
        {
            "a": {**tenant, "is_household_head": True},
            "b": tenant,
            "adult": {"age": 30, "is_liable_for_household_rent": False},
        },
        [
            (["a"], {"benunit_rent": 3_000}),
            (["b"], {"benunit_rent": 9_000}),
            (["adult"], {}),
        ],
        {"rent": 12_000, "tenure_type": "RENT_FROM_COUNCIL"},
    )
    before = simulate([home])
    deductions = "housing_benefit_non_dep_deductions"
    # £20.40 a week, a quarter and three quarters of it, for 52 weeks.
    parts = [265.20, 795.60, 0]
    np.testing.assert_allclose(values(before, deductions), parts, atol=0.005)
    for rate, rents in [(0.1, [3_300, 9_900, 0]), (-0.2, [2_400, 7_200, 0])]:
        after = simulate([home], change(rate))
        np.testing.assert_allclose(values(after, deductions), parts, atol=0.005)
        np.testing.assert_allclose(
            values(after, "housing_benefit_eligible_rent"), rents, atol=0.005
        )


def reform_of(rate, alter):
    """A reform that changes rents by ``rate`` and also does ``alter``."""

    def set_rate(parameters):
        parameters.gov.contrib.policyengine.economy.rent.update(
            period=f"year:{YEAR}:1", value=rate
        )
        return parameters

    class rents_and_more(Reform):
        def apply(self):
            alter(self)
            self.modify_parameters(set_rate)

    return rents_and_more


def replace(name):
    """Every home with a rent then owes £3,000."""

    def owed(population, period):
        return 3_000 * (population.household("rent", period) > 0)

    class personal_rent(Variable):
        value_type = float
        entity = Person
        definition_period = periods.YEAR

        def formula(person, period):
            return owed(person, period)

    class benunit_rent(Variable):
        value_type = float
        entity = BenUnit
        definition_period = periods.YEAR

        def formula(benunit, period):
            return owed(benunit, period)

    replacement = {"personal_rent": personal_rent, "benunit_rent": benunit_rent}[name]
    return lambda system: system.update_variable(replacement)


def neutralize(name):
    return lambda system: system.neutralize_variable(name)


def switch_off(name):
    """Through gov.abolitions, which current law doesn't hold."""
    switch = {name: {"values": {"2000-01-01": True}}}
    return lambda system: system.parameters.gov.add_child(
        "abolitions", ParameterNode("gov.abolitions", data=switch)
    )


def council_tenant(rent):
    return one_adult(
        family={"would_claim_uc": True}, rent=rent, tenure_type="RENT_FROM_COUNCIL"
    )


ELIGIBLE_RENTS = ("uc_eligible_rent", "housing_benefit_eligible_rent")


@pytest.mark.parametrize("name", ["personal_rent", "benunit_rent"])
@pytest.mark.parametrize("rate", [-0.5, 0.1])
@pytest.mark.parametrize("rents", [[6_000], [6_000, 8_000], [6_000, 6_000]])
def test_a_rent_a_reform_replaces_is_changed_once(name, rate, rents):
    """Half of £6,000 is the £3,000 that the reform puts in its place. That
    match, in one home or in both, doesn't make it the model's own amount."""
    homes = [council_tenant(rent) for rent in rents]
    after = simulate(homes, reform_of(rate, replace(name)))
    for variable in ELIGIBLE_RENTS:
        np.testing.assert_allclose(
            values(after, variable), 3_000 * (1 + rate), err_msg=variable
        )
    # Universal Credit's standard allowance is £424.90 a month: with rents down
    # 50%, £5,098.80 + £1,500 = £6,598.80, whoever else is there.
    np.testing.assert_allclose(
        values(after, "universal_credit"), 5_098.80 + 3_000 * (1 + rate), atol=0.01
    )
    # The household's own rent isn't the reform's.
    np.testing.assert_allclose(
        values(after, "housing_costs"), np.multiply(rents, 1 + rate)
    )


@pytest.mark.parametrize("remove", [neutralize, switch_off])
@pytest.mark.parametrize("name", ["personal_rent", "benunit_rent"])
@pytest.mark.parametrize("rents", [[6_000], [6_000, 0], [6_000, 8_000]])
def test_a_reform_that_removes_a_rent_still_removes_it(remove, name, rents):
    homes = [council_tenant(rent) for rent in rents]
    after = simulate(homes, reform_of(0.1, remove(name)))
    for variable in ELIGIBLE_RENTS:
        np.testing.assert_allclose(values(after, variable), 0, err_msg=variable)
    np.testing.assert_allclose(values(after, "housing_costs"), np.multiply(rents, 1.1))


@pytest.mark.parametrize("name", ["personal_rent", "benunit_rent"])
def test_a_reform_that_leaves_some_people_out_leaves_them_out(name):
    """The model's formula stays, for people over State Pension age only."""

    def for_pensioners(system):
        limit = "is_SP_age" if name == "personal_rent" else "pensioners_only"
        if name == "benunit_rent":

            class pensioners_only(Variable):
                value_type = bool
                entity = BenUnit
                label = "Family with somebody over State Pension age"
                definition_period = periods.YEAR

                def formula(benunit, period):
                    return benunit.any(benunit.members("is_SP_age", period))

            system.add_variable(pensioners_only)
        system.update_variable(type(name, (Variable,), {"defined_for": limit}))

    homes = [council_tenant(6_000), council_tenant(8_000)]
    homes[1][0]["adult"]["age"] = 80
    after = simulate(homes, reform_of(0.1, for_pensioners))
    for variable in ELIGIBLE_RENTS:
        np.testing.assert_allclose(
            values(after, variable), [0, 8_800], err_msg=variable
        )


def test_without_a_change_a_rent_keeps_its_precision():
    """A rent in 64 bits would move later results by a fraction of a penny."""
    from policyengine_uk.utils.contributed_rent import raised_rent

    sim = simulate([one_adult(person={"rent_paid_as_lodger": 5_200}, rent=6_000)])
    person, home = sim.populations["person"], sim.populations["household"]
    assert raised_rent(person, "rent_paid_as_lodger", str(YEAR)).dtype == np.float32
    assert raised_rent(home, "rent", str(YEAR)).dtype == np.float32


def test_stamp_duty_without_a_grant():
    homes = [market_renter(rent=130_000)]
    for reform in (None, change(0.1)):
        duty = values(simulate(homes, reform), "sdlt_on_residential_property_rent")
        assert duty[0] == pytest.approx(0, abs=0.01)


def test_london_lease_uses_the_raised_rent_once():
    # £45,000 times the ten-year discount sum gives £374,247.24.
    homes = [market_renter(region="LONDON", rent=30_000, new_residential_lease_term=10)]
    duty = "sdlt_on_residential_property_rent"
    assert values(simulate(homes), duty)[0] == pytest.approx(1_244.98, abs=0.01)
    after = simulate(homes, change(0.5))
    assert values(after, duty)[0] == pytest.approx(2_492.47, abs=0.01)
    assert values(after, duty, YEAR + 1)[0] == pytest.approx(0, abs=0.01)


def test_raised_rent_at_the_residential_nil_band():
    # £86,250 x 1.5 / 1.035 = £125,000. A penny more starts the charge.
    homes = [
        market_renter(rent=rent, new_residential_lease_term=1)
        for rent in (86_249.99, 86_250, 86_250.01)
    ]
    duty = values(simulate(homes, change(0.5)), "sdlt_on_residential_property_rent")
    assert duty == pytest.approx([0, 0, 0.01 * 1.5 / 1.035 * 0.01], abs=0.01)
    assert list(duty > 0) == [False, False, True]
