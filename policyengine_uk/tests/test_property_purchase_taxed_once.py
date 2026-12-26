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
def test_a_purchase_entered_for_part_of_a_year_is_refused(name, value, period):
    # Core would read the entry in the year after. The message names the model
    # year of the purchase: February 2027 is in 2026-27, so that is 2026 too.
    message = f"{name} is an annual input.* model year: 2026 for"
    with pytest.raises(ValueError, match=message):
        Simulation(situation=situation(**{name: {period: value}}))

    simulation = Simulation(situation=situation())
    simulation.set_input(name, period, [value])
    with pytest.raises(ValueError, match=message):
        tax(simulation, 2026)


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
def test_an_entry_for_the_year_does_not_hide_one_for_part_of_it(name, value, years):
    # The simulation reads the year of an entry from storage. 2025 is the year
    # it reads while it is built, and 2026 the year of the June entry.
    message = f"{name} is an annual input.* model year: 2026 for"
    june, annual = {"2026-06": value}, {str(year): value for year in years}
    nil = {str(year): type(value)(0) for year in years}
    for household in (
        situation(**{name: {**nil, **june}}),
        two_homes({name: june}, {name: annual}),
        two_homes({name: annual}, {name: june}),
    ):
        with pytest.raises(ValueError, match=message):
            tax(Simulation(situation=household), 2026)


@pytest.mark.parametrize("name, value", INPUTS)
@pytest.mark.parametrize("read_first", [True, False])
def test_an_entry_added_for_part_of_a_year_is_refused(name, value, read_first):
    message = f"{name} is an annual input.* model year: 2026 for"
    simulation = Simulation(
        situation=situation(**{name: {2025: value, 2026: value, 2027: value}})
    )
    if read_first:
        before = {year: tax(simulation, year) for year in (2025, 2026, 2027)}
    for copy in (simulation.get_branch("branch"), simulation.clone(), simulation):
        copy.set_input(name, "2026-06", [value])
        for simulated in (copy, copy.clone(), copy.get_branch("nested")):
            for year in (2025, 2026, 2027, 2028):
                with pytest.raises(ValueError, match=message):
                    simulated.calculate(name, year)
                with pytest.raises(ValueError, match=message):
                    tax(simulated, year)
        if copy is not simulation and read_first:
            # The branch and the clone leave the original as it was.
            after = {year: tax(simulation, year) for year in before}
            assert after == before
    # Core keeps a June entry of an annual input as the year from 1 June.
    # Taking it out again gives the annual entries back.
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
