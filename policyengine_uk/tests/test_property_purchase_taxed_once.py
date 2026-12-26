"""A property purchase entered for one year is taxed in that year only (#3268).

Stamp Duty Land Tax is charged on a transaction (Finance Act 2003 s. 55), once,
by reference to its effective date (ss. 76 and 119). In a household situation a
purchase therefore belongs to the period it is entered for. In a dataset the
buyers stand for each later year's buyers, so there it carries forward.

The expected charges are worked by hand from s. 55 Tables A and B and Schedule
4ZA paragraph 1, on the rates that apply from April 2025:

- Main home, £300,000: 2% x £125,000 + 5% x £50,000 = £5,000.
- Additional dwelling, £300,000: 5% x £125,000 + 7% x £125,000
  + 10% x £50,000 = £20,000.
- Additional dwelling, £200,000: 5% x £125,000 + 7% x £75,000 = £11,500.
- Non-residential property, £400,000: 2% x £100,000 + 5% x £150,000 = £9,500.
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

ADDITIONAL = "additional_residential_property_purchased"
NON_RESIDENTIAL = "non_residential_property_purchased"
MAIN_PRICE = "main_residential_property_purchased"
SDLT = "stamp_duty_land_tax"


def situation(**household):
    return {
        "people": {"adult": {"age": {2026: 40}}},
        "benunits": {"family": {"members": ["adult"]}},
        "households": {
            "home": {
                "members": ["adult"],
                "region": {2026: "LONDON"},
                "rent": {2026: 0},
                **household,
            }
        },
    }


def tax(simulation, year):
    return float(simulation.calculate(SDLT, year)[0])


PURCHASES = {
    "main home": (
        {"property_purchased": {2026: True}, "main_residence_value": {2026: 300_000}},
        5_000,
    ),
    "additional dwelling": ({ADDITIONAL: {2026: 300_000}}, 20_000),
    "non-residential": ({NON_RESIDENTIAL: {2026: 400_000}}, 9_500),
    # The price paid replaces the home's value in 2026 only. In 2027 the price
    # is the home's value if the flag still holds, so the flag must end too.
    "main home with its price": (
        {
            "property_purchased": {2026: True},
            "main_residence_value": {2026: 500_000},
            MAIN_PRICE: {2026: 300_000},
        },
        5_000,
    ),
}


@pytest.mark.parametrize(
    "purchase, charge", list(PURCHASES.values()), ids=list(PURCHASES)
)
@pytest.mark.parametrize("years", [(2026, 2027, 2028), (2028, 2027, 2026)])
def test_a_purchase_is_taxed_in_its_own_year_only(purchase, charge, years):
    simulation = Simulation(situation=situation(**purchase))
    charges = {year: tax(simulation, year) for year in years}
    assert charges == pytest.approx({2026: charge, 2027: 0, 2028: 0}, abs=0.01)


def test_each_years_purchase_is_taxed_on_its_own_price():
    simulation = Simulation(
        situation=situation(**{ADDITIONAL: {2026: 300_000, 2028: 200_000}})
    )
    charges = {year: tax(simulation, year) for year in range(2026, 2030)}
    assert charges == pytest.approx(
        {2026: 20_000, 2027: 0, 2028: 11_500, 2029: 0}, abs=0.01
    )


def test_a_purchase_entered_for_two_years_applies_to_both():
    simulation = Simulation(situation=situation())
    simulation.set_input(ADDITIONAL, "year:2026:2", [300_000])
    charges = {year: tax(simulation, year) for year in (2026, 2027, 2028)}
    assert charges == pytest.approx({2026: 20_000, 2027: 20_000, 2028: 0}, abs=0.01)


@pytest.mark.parametrize("years", [(2026, 2027, 2028, 2029), (2029, 2028, 2027, 2026)])
@pytest.mark.parametrize("long_entry_first", [True, False])
def test_a_later_entry_leaves_the_other_years_of_a_longer_one(years, long_entry_first):
    entries = [("year:2026:3", 300_000), (2027, 200_000)]
    simulation = Simulation(situation=situation())
    for period, price in entries if long_entry_first else entries[::-1]:
        simulation.set_input(ADDITIONAL, period, [price])
    for copy in (simulation, simulation.clone(), simulation.get_branch("copy")):
        charges = {year: tax(copy, year) for year in years}
        assert charges == pytest.approx(
            {2026: 20_000, 2027: 11_500, 2028: 20_000, 2029: 0}, abs=0.01
        )


def test_a_situation_can_enter_overlapping_periods():
    simulation = Simulation(
        situation=situation(**{ADDITIONAL: {"year:2026:3": 300_000, "2027": 0}})
    )
    charges = {year: tax(simulation, year) for year in (2026, 2027, 2028, 2029)}
    assert charges == pytest.approx(
        {2026: 20_000, 2027: 0, 2028: 20_000, 2029: 0}, abs=0.01
    )


@pytest.mark.parametrize(
    "name, value",
    [("property_purchased", True), (ADDITIONAL, 300_000), (NON_RESIDENTIAL, 400_000)],
)
@pytest.mark.parametrize("period", ["2026-06", "year:2026-04", "2027-02"])
def test_dated_purchase_creates_no_annual_tax(name, value, period):
    # The annual model cannot price a purchase within the year.
    home = {"main_residence_value": {2026: 300_000}}
    built = Simulation(situation=situation(**home, **{name: {period: value}}))
    simulation = Simulation(situation=situation(**home))
    simulation.set_input(name, period, [value])
    for sim in (built, simulation):
        assert tax(sim, 2026) == pytest.approx(0, abs=0.01)
        assert tax(sim, 2027) == 0


CHARGES = {"property_purchased": 5_000, ADDITIONAL: 20_000, NON_RESIDENTIAL: 9_500}


INPUTS = [("property_purchased", True), (ADDITIONAL, 300_000), (NON_RESIDENTIAL, 1)]


MID_JANUARY = ["year:2026-01-15", "month:2026-01-15", "year:2026-01-02:2"]


@pytest.mark.parametrize("name, value", INPUTS)
@pytest.mark.parametrize("period", MID_JANUARY)
def test_a_purchase_entered_from_within_january_is_refused(name, value, period):
    # Give the model year even when Core would reject the day itself.
    # 15 January 2026 is in 2025-26.
    message = f"{name} is an annual input.* model year: 2025 for"
    household = situation(**{name: {period: value}})
    with pytest.raises(ValueError, match=message):
        Simulation(situation=household)
    # A single home can also be given without a name.
    household["household"] = household.pop("households")["home"]
    with pytest.raises(ValueError, match=message):
        Simulation(situation=household)
    axis = {"name": name, "count": 2, "min": 0, "max": 1, "period": period}
    with pytest.raises(ValueError, match=message):
        Simulation(situation={**situation(), "axes": [[axis]]})
    # Core refuses such an entry itself when it is added later.
    simulation = Simulation(situation=situation())
    with pytest.raises(ValueError, match="anchored mid-month"):
        simulation.set_input(name, period, [value])


@pytest.mark.parametrize("name, value", INPUTS)
@pytest.mark.parametrize("period", MID_JANUARY[:2])
@pytest.mark.parametrize("annual_first", [True, False])
def test_an_entry_from_within_january_never_replaces_the_years_own(
    name, value, period, annual_first
):
    # For an additional dwelling, replacing £200,000 with £300,000 would
    # raise the charge from £11,500 to £20,000. Reject either entry order.
    annual = ("2026", 200_000 if name == ADDITIONAL else value)
    part = (period, value)
    entries = dict([annual, part] if annual_first else [part, annual])
    homes = [{name: dict([annual])}, {name: dict([part])}]
    for household in (
        situation(**{name: entries}),
        two_homes(*(homes if annual_first else homes[::-1])),
    ):
        with pytest.raises(ValueError, match="starts on 2026-01-15"):
            Simulation(situation=household)


def test_an_empty_entry_from_within_january_is_no_entry():
    entries = {"2026": 200_000, "year:2026-01-15": None}
    simulation = Simulation(situation=situation(**{ADDITIONAL: entries}))
    assert tax(simulation, 2026) == pytest.approx(11_500, abs=0.01)


def two_homes(first, second):
    """A situation with one adult in each of two homes in London."""
    homes = {"one": first, "two": second}
    return {
        "people": {f"adult {home}": {"age": {2026: 40}} for home in homes},
        "benunits": {
            f"family {home}": {"members": [f"adult {home}"]} for home in homes
        },
        "households": {
            f"home {home}": {
                "members": [f"adult {home}"],
                "region": {2026: "LONDON"},
                "rent": {2026: 0},
                **inputs,
            }
            for home, inputs in homes.items()
        },
    }


@pytest.mark.parametrize("name, value", INPUTS)
@pytest.mark.parametrize("years", [(2025,), (2026,), (2025, 2026)])
def test_june_supplies_no_annual_amount_in_either_home(name, value, years):
    price = 200_000 if name == ADDITIONAL else value
    june, annual = {"2026-06": value}, {str(year): price for year in years}
    nil = {str(year): type(value)(0) for year in years}
    charge = 0 if name == NON_RESIDENTIAL else CHARGES[name]  # £1 premises
    yearly = (11_500 if name == ADDITIONAL else charge) if 2026 in years else 0
    # June creates no annual charge, even without an annual override.
    single = [0]
    for household, expected in (
        (situation(**{name: {**nil, **june}}), single),
        (situation(**{name: {**june, **nil}}), single),
        (two_homes({name: june}, {name: annual}), [0, yearly]),
        (two_homes({name: annual}, {name: june}), [yearly, 0]),
    ):
        for home in household["households"].values():
            home["main_residence_value"] = {2026: 300_000}
        sim = Simulation(situation=household)
        assert sim.calculate(SDLT, 2026).tolist() == pytest.approx(expected, abs=0.01)
        assert not sim.calculate(SDLT, 2027).any()


@pytest.mark.parametrize("name, value", INPUTS)
@pytest.mark.parametrize("read_first", [True, False])
def test_a_later_partial_entry_preserves_the_annual_amount(name, value, read_first):
    charge = 0 if name == NON_RESIDENTIAL else CHARGES[name]
    simulation = Simulation(
        situation=situation(
            main_residence_value={year: 300_000 for year in (2025, 2026, 2027)},
            **{name: {2025: value, 2026: value, 2027: value}},
        )
    )
    if read_first:
        before = {year: tax(simulation, year) for year in (2025, 2026, 2027)}
    for copy in (simulation.get_branch("branch"), simulation.clone(), simulation):
        copy.set_input(name, "2026-06", [type(value)(0)])
        for simulated in (copy, copy.clone(), copy.get_branch("nested")):
            for year in (2025, 2026, 2027, 2028):
                assert simulated.calculate(name, year)[0] == (
                    value if year < 2028 else 0
                )
                assert tax(simulated, year) == (charge if year < 2028 else 0)
        if copy is not simulation and read_first:
            after = {year: tax(simulation, year) for year in before}
            assert after == before
    simulation.delete_arrays(name, "year:2026-06")
    assert simulation.calculate(name, 2026)[0] == value


def test_two_homes_with_annual_entries_are_taxed_on_their_own():
    simulation = Simulation(
        situation=two_homes(
            {ADDITIONAL: {2026: 300_000}}, {ADDITIONAL: {2025: 200_000, 2026: 200_000}}
        )
    )
    charges = [simulation.calculate(SDLT, year).tolist() for year in (2025, 2026, 2027)]
    assert charges == [
        pytest.approx([0, 11_500], abs=0.01),
        pytest.approx([20_000, 11_500], abs=0.01),
        [0, 0],
    ]


def test_a_january_purchase_is_taxed_in_its_own_year():
    simulation = Simulation(situation=situation(**{ADDITIONAL: {"2026-01": 300_000}}))
    charges = {year: tax(simulation, year) for year in (2026, 2027)}
    assert charges == pytest.approx({2026: 20_000, 2027: 0}, abs=0.01)


def test_a_reform_its_baseline_and_copies_tax_the_purchase_once():
    simulation = Simulation(
        situation=situation(**{ADDITIONAL: {2026: 300_000}}),
        reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000},
    )
    for copy in (
        simulation,
        simulation.baseline,
        simulation.clone(),
        simulation.get_branch("copy"),
    ):
        assert tax(copy, 2026) == pytest.approx(20_000, abs=0.01)
        assert tax(copy, 2027) == 0


GROSS = "lifetime_isa_withdrawals"
ALLOCATION = "lifetime_isa_withdrawals_towards_first_home"
ISA_CHARGE = "lifetime_isa_withdrawal_charge"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("long_period", ["year:2026:3", "year:2025:3"])
@pytest.mark.parametrize("dated", ["2026-06", "2027-02", "year:2026-04:2"])
@pytest.mark.parametrize(
    "name,amount,outcome,charge",
    [
        (ADDITIONAL, 300_000, SDLT, 20_000),
        (GROSS, 10_000, ISA_CHARGE, 2_500),
    ],
)
def test_dated_entry_leaves_another_homes_longer_entry(
    reverse, long_period, dated, name, amount, outcome, charge
):
    home = two_homes({}, {})
    rows = list(home["households" if name == ADDITIONAL else "people"].values())
    rows[int(reverse)][name] = {long_period: amount}
    rows[int(not reverse)][name] = {dated: 200_000 if name == ADDITIONAL else amount}
    sim = Simulation(situation=home)
    expected = [0, charge] if reverse else [charge, 0]
    for year in (2026, 2027):
        assert sim.calculate(outcome, year).tolist() == pytest.approx(
            expected, abs=0.01
        )
    assert not sim.calculate(outcome, 2029).any()


@pytest.mark.parametrize("first", ["year:2026:3", "2026-01"])
def test_june_does_not_replace_purchase_at_start_of_year(first):
    sim = Simulation(
        situation=situation(**{ADDITIONAL: {first: 300_000, "2026-06": 200_000}})
    )
    assert tax(sim, 2026) == pytest.approx(20_000, abs=0.01)
    assert tax(sim, 2027) == pytest.approx(
        0 if first == "2026-01" else 20_000, abs=0.01
    )


@pytest.mark.parametrize("month", ["2026-02", "2026-03"])
def test_first_home_withdrawal_before_april_completion(month):
    home = situation(
        property_purchased={2026: True},
        main_residence_value={2026: 200_000},
        main_residential_property_purchased_is_first_home={2026: True},
        main_residential_property_purchased_with_mortgage={2026: True},
        main_residential_property_purchased_is_in_uk={2026: True},
    )
    home["people"]["adult"] = {
        "age": {2025: 35},
        "lifetime_isa_first_time_buyer": {2025: True},
        "lifetime_isa_months_since_first_payment": {2025: 24},
        GROSS: {month: 10_000},
        ALLOCATION: {month: 10_000},
    }
    sim = Simulation(situation=home)
    for year in (2025, 2026, 2027):
        assert sim.calculate(ISA_CHARGE, year)[0] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize(
    "region,month,year,price,outcome",
    [
        ("LONDON", "2020-09", 2020, 300_000, SDLT),
        ("SCOTLAND", "2020-09", 2020, 240_000, "land_and_buildings_transaction_tax"),
        ("WALES", "2020-09", 2020, 240_000, "land_transaction_tax"),
        ("LONDON", "2018-02", 2017, 300_000, SDLT),
    ],
)
def test_dated_purchase_does_not_apply_earlier_rates(
    region, month, year, price, outcome
):
    home = situation(
        region={year: region},
        rent={year: 0},
        property_purchased={month: True},
        main_residence_value={year: price},
        main_residential_property_purchased_is_first_home={year: year == 2017},
    )
    home["people"]["adult"]["age"] = {year: 40}
    sim = Simulation(situation=home)
    for when in (year, year + 1, year + 2):
        assert sim.calculate(outcome, when)[0] == pytest.approx(0, abs=0.01)


TRANSACTIONS = {
    "property_purchased": True,
    ADDITIONAL: 300_000,
    NON_RESIDENTIAL: 400_000,
    GROSS: 10_000,
    ALLOCATION: 10_000,
}


@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize(
    "route",
    [
        "2026",
        "year:2026-04",
        "month:2026-04:12",
        "2026-06",
        "2026-06-15",
        "axis",
        "edit",
    ],
)
@pytest.mark.parametrize("name, value", TRANSACTIONS.items())
def test_only_annual_routes_supply_a_transaction(name, value, route, count):
    home = situation() if count == 1 else two_homes({}, {})
    for row in home["households"].values():
        row["main_residence_value"] = {2026: 300_000}
    isa = name in (GROSS, ALLOCATION)
    rows = list(home["people" if isa else "households"].values())
    charge = {**CHARGES, GROSS: 2_500, ALLOCATION: 0}[name]
    # Only the annual route contributes to the first household's annual result.
    expected = [charge if route == "2026" else 0]
    values = [value if route == "2026" else type(value)(0)]
    if count == 2:
        # The other household supplies its own annual entry.
        rows[1][name] = {2026: 200_000 if name == ADDITIONAL else value}
        expected.append(11_500 if name == ADDITIONAL else charge)
        values.append(rows[1][name][2026])
    if route == "axis":
        home["axes"] = [[dict(name=name, period="2026-06", count=2, min=0, max=value)]]
        expected = [0, *expected[1:], *expected]
        values = [0, *values[1:], *values]
    elif route != "edit":
        rows[0][name] = {route: value}
    sim = Simulation(situation=home)
    if route == "edit":
        sim.calculate(name, 2026)
        sim.set_input(name, "2026-06", [value, *values[1:]])
    outcome = ISA_CHARGE if isa else SDLT
    assert sim.calculate(name, 2026).tolist() == pytest.approx(values, abs=0.01)
    assert sim.calculate(outcome, 2026).tolist() == pytest.approx(expected, abs=0.01)
    assert not sim.calculate(name, 2027).any()
    assert not sim.calculate(outcome, 2027).any()


@pytest.mark.parametrize("count", [1, 2])
def test_synthetic_buyers_and_savers_carry_forward(count):
    data = dataset(2026)
    for table in (data.person, data.benunit, data.household):
        if count == 2:
            table.loc[1] = table.loc[0]
            for column in table:
                if column.endswith("_id"):
                    table.loc[1, column] = 2
    data.person[GROSS] = 10_000
    data.person[ALLOCATION] = 10_000
    sim = Simulation(dataset=UKMultiYearDataset(datasets=[data]))
    for year in (2026, 2027):
        for name, value in TRANSACTIONS.items():
            assert sim.calculate(name, year).tolist() == [value] * count
        assert sim.calculate(SDLT, year).tolist() == [29_500] * count
        assert sim.calculate(ISA_CHARGE, year).tolist() == [2_500] * count


def test_june_edits_create_no_annual_charge():
    sim = Simulation(situation=two_homes({ADDITIONAL: {2026: 0}}, {}))
    # Neither June edit supplies an annual purchase.
    for price, charge in ((200_000, 0), (300_000, 0)):
        sim.set_input(ADDITIONAL, "2026-06", [300_000, price])
        assert sim.calculate(SDLT, 2026).tolist() == pytest.approx(
            [0, charge], abs=0.01
        )
        assert not sim.calculate(SDLT, 2027).any()
    sim.set_input(ADDITIONAL, 2026, [300_000, 200_000])
    assert sim.calculate(SDLT, 2026).tolist() == [20_000, 11_500]


def test_an_annual_value_wins_over_a_dated_axis():
    home = situation(**{ADDITIONAL: {2026: 200_000}})
    axis = dict(name=ADDITIONAL, period="2026-06", count=2, min=0, max=300_000)
    home["axes"] = [[axis]]
    assert Simulation(situation=home).calculate(SDLT, 2026).tolist() == [11_500, 11_500]
    home["axes"] = [[axis, {**axis, "period": "2026"}]]
    assert Simulation(situation=home).calculate(SDLT, 2026).tolist() == [0, 20_000]


def test_a_second_additional_home_needs_its_own_entry():
    for later, charge in (({}, 0), ({2027: 300_000}, 20_000)):
        sim = Simulation(situation=situation(**{ADDITIONAL: {2026: 300_000, **later}}))
        assert tax(sim, 2026) == 20_000
        assert tax(sim, 2027) == charge
        assert tax(sim, 2028) == 0


def dataset(year):
    """One household that buys an additional dwelling and business premises."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
                "property_purchased": [True],
                ADDITIONAL: [300_000.0],
                NON_RESIDENTIAL: [400_000.0],
            }
        ),
        fiscal_year=year,
    )


def test_a_datasets_buyers_carry_past_its_last_year():
    # The container holds 2026 alone, so 2028 has only what carries forward.
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[dataset(2026)]))
    for year in (2026, 2028):
        assert simulation.calculate("property_purchased", year).tolist() == [True]
        assert simulation.calculate(ADDITIONAL, year).tolist() == [300_000]
        assert simulation.calculate(NON_RESIDENTIAL, year).tolist() == [400_000]
        assert tax(simulation, year) == pytest.approx(20_000 + 9_500, abs=0.01)


def test_a_projected_datasets_buyers_stay_in_every_year():
    simulation = Simulation(dataset=dataset(2026))
    for year in (2026, 2027, 2032, 2034):
        assert simulation.calculate("property_purchased", year).tolist() == [True]
        assert simulation.calculate(ADDITIONAL, year)[0] >= 300_000
        assert simulation.calculate(NON_RESIDENTIAL, year)[0] >= 400_000


@pytest.mark.parametrize("receiver_is_data", [True, False])
@pytest.mark.parametrize("donor_is_data", [True, False])
def test_purchases_keep_their_rule_when_another_simulation_takes_them(
    donor_is_data, receiver_is_data
):
    def build(is_data):
        if is_data:
            return Simulation(dataset=UKMultiYearDataset(datasets=[dataset(2026)]))
        return Simulation(situation=situation(**{ADDITIONAL: {2026: 300_000}}))

    donor = build(donor_is_data)
    receiver = build(receiver_is_data)
    tax(donor, 2027)
    tax(receiver, 2027)
    receiver.build_from_populations(donor.populations)
    # A third simulation takes them from the second.
    third = build(receiver_is_data)
    third.build_from_populations(receiver.populations)

    charges = {2026: 29_500, 2027: 29_500} if donor_is_data else {2026: 20_000, 2027: 0}
    for simulation in (receiver, receiver.clone(), receiver.get_branch("copy"), third):
        assert {year: tax(simulation, year) for year in charges} == pytest.approx(
            charges, abs=0.01
        )

    # New people from a situation bring their own rule.
    receiver.build_from_situation(situation(**{ADDITIONAL: {2026: 300_000}}))
    assert tax(receiver, 2027) == 0


@pytest.mark.parametrize("name", ["property_purchased", ADDITIONAL, NON_RESIDENTIAL])
def test_the_purchases_stay_plain_inputs(name):
    # The web app offers only plain inputs when a user adds a household fact.
    system = Simulation(situation=situation()).tax_benefit_system
    assert system.variables[name].is_input_variable()


@pytest.mark.parametrize("later, charge", [({}, 0), ({2027: 4_000}, 1_000)])
def test_first_home_withdrawal_ends_with_the_purchase(later, charge):
    # ISA Regulations 1998 Schedule paras 5 and 6. The qualifying £10,000
    # is exempt. Only a fresh ordinary withdrawal costs 25% of £4,000.
    home = situation(
        property_purchased={2026: True},
        main_residence_value={2026: 200_000},
        main_residential_property_purchased_is_first_home={2026: True},
        main_residential_property_purchased_with_mortgage={2026: True},
        main_residential_property_purchased_is_in_uk={2026: True},
    )
    home["people"]["adult"] = {
        "age": {2026: 35},
        "lifetime_isa_first_time_buyer": {2026: True},
        "lifetime_isa_months_since_first_payment": {2026: 24},
        "lifetime_isa_withdrawals": {2026: 10_000, **later},
        "lifetime_isa_withdrawals_towards_first_home": {2026: 10_000},
    }
    simulation = Simulation(situation=home)
    for year, expected in ((2026, 0), (2027, charge), (2028, 0)):
        assert tax(simulation, year) == 0
        assert (
            simulation.calculate("lifetime_isa_withdrawal_charge", year)[0] == expected
        )
        gross = 10_000 if year == 2026 else later.get(year, 0)
        assert simulation.calculate("lifetime_isa_withdrawals", year)[0] == gross
        applied = simulation.calculate(
            "lifetime_isa_withdrawals_towards_first_home", year
        )
        assert applied[0] == (10_000 if year == 2026 else 0)


def test_dataset_withdrawals_still_carry_forward():
    data = dataset(2026)
    data.person["lifetime_isa_withdrawals"] = [10_000.0]
    data.person["lifetime_isa_withdrawals_towards_first_home"] = [8_000.0]
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[data]))
    assert simulation.calculate("lifetime_isa_withdrawals", 2027)[0] == 10_000
    applied = simulation.calculate("lifetime_isa_withdrawals_towards_first_home", 2027)
    assert applied[0] == 8_000
