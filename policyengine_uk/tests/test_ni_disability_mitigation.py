"""Synthetic households for SR 2016/250, Part 3."""

from collections import Counter
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.dataset_schema import InputLeftOutWarning
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.model_api import add
from policyengine_uk.variables.gov.gov_spending import GOV_SPENDING_VARIABLES
from policyengine_uk.variables.household.income.household_benefits import (
    HOUSEHOLD_BENEFIT_VARIABLES,
)
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS,
)

PAYMENT = "ni_pip_supplementary_payment"
WEEKS = "ni_pip_supplementary_payment_weeks"


def home(
    year=2025,
    dla=139.75,
    pip=82.30,
    weeks=52,
    region="NORTHERN_IRELAND",
    award_entered=True,
):
    person = {"age": {year: 40}, "pip": {year: pip * 52}}
    if award_entered:
        person["pip_at_reassessment_weekly"] = {year: pip}
    if dla is not None:
        person["pre_transfer_dla_weekly"] = {year: dla}
    if weeks is not None:
        person["ni_pip_supplementary_payment_weeks"] = {year: weeks}
    return Simulation(
        situation={
            "people": {"p": person},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {year: region}}},
        }
    )


def test_drop_from_dla_to_pip():
    # £57.45 x 75% = £43.0875, truncated under reg 10(2) before multiplying.
    assert home().calculate(PAYMENT, 2025)[0] == pytest.approx(2240.16, abs=0.001)


@pytest.mark.parametrize(
    "dla, expected",
    [(92.29, 0), (92.30, 7.50), (92.31, 7.50), (92.32, 7.51)],
)
def test_weekly_threshold_and_truncation(dla, expected):
    assert home(dla=dla, weeks=1).calculate(PAYMENT, 2025)[0] == pytest.approx(expected)


@pytest.mark.parametrize(
    "inputs",
    [
        {"pip": 0},
        {"dla": None},
        {"weeks": None},
        {"weeks": -1},
        {"region": "LONDON"},
        {"region": "WALES"},
        {"region": "SCOTLAND"},
    ],
)
def test_no_payment(inputs):
    assert home(**inputs).calculate(PAYMENT, 2025)[0] == 0


@pytest.mark.parametrize(
    "year, weeks",
    [
        (2015, 0),
        (2016, 38),
        (2017, 53),
        (2018, 53),
        (2019, 52),
        (2020, 0),
        (2021, 10),
        (2022, 53),
        (2023, 53),
        (2024, 53),
        (2025, 53),
        (2026, 53),
        (2027, 52),
        (2028, 0),
    ],
)
def test_tax_year_limits(year, weeks):
    # At most one award date per seven days, including partial boundary weeks.
    sim = home(year=year, dla=100, pip=80, weeks=54)
    assert sim.calculate(PAYMENT, year)[0] == 15 * weeks


def test_income_and_disregards():
    paid, unpaid = home(), home(weeks=0)
    for name in (
        "household_benefits",
        "gov_spending",
        "household_net_income",
        "pre_budget_change_household_benefits",
        "pre_budget_change_household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
    ):
        change = paid.calculate(name, 2025)[0] - unpaid.calculate(name, 2025)[0]
        assert change == pytest.approx(2240.16, abs=0.01), name
    for name in (
        "pip",
        "income_tax",
        "taxable_social_security_income",
        "universal_credit",
        "housing_benefit",
        "income_support",
        "pension_credit",
        "esa_income",
        "jsa_income",
        "working_tax_credit",
        "child_tax_credit",
        "council_tax_benefit",
    ):
        np.testing.assert_array_equal(
            paid.calculate(name, 2025), unpaid.calculate(name, 2025)
        )


def test_omitted_inputs_preserve_original_sums_bit_for_bit():
    rng = np.random.default_rng(3378)
    people, units, homes = {}, {}, {}
    for i, region in enumerate(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"] * 5):
        key = str(i)
        people[key] = {
            "age": {2025: int(rng.integers(20, 80))},
            "employment_income": {2025: float(rng.uniform(0, 60000))},
            "pip": {2025: float(rng.uniform(0, 7000))},
        }
        units[key] = {"members": [key]}
        homes[key] = {"members": [key], "region": {2025: region}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    assert not sim.calculate(PAYMENT, 2025).any()
    household = sim.populations["household"]
    period = sim.get_holder(PAYMENT).get_known_periods()[0]
    for name, terms in (
        ("household_benefits", HOUSEHOLD_BENEFIT_VARIABLES),
        ("gov_spending", GOV_SPENDING_VARIABLES),
        ("hbai_benefits", sim.tax_benefit_system.variables["hbai_benefits"].adds),
        (
            "hbai_household_net_income_before_reset_to_zero",
            HBAI_HOUSEHOLD_NET_INCOME_ADDS,
        ),
    ):
        original = add(household, period, [term for term in terms if term != PAYMENT])
        if name == "hbai_household_net_income_before_reset_to_zero":
            original -= add(household, period, HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS)
        assert (
            sim.calculate(name, 2025).tobytes() == original.astype(np.float32).tobytes()
        ), name


@pytest.mark.parametrize(
    "year, dla, award, current, expected",
    [
        (2025, 148.40, 137.25, 139.60, 8.36),
        (2026, 150.95, 139.60, 144.90, 8.51),
        (2024, 139.10, 128.65, 137.25, 7.83),
        (2023, 156.90, 126.35, 139.10, 22.91),
    ],
)
def test_reassessment_before_april(year, dla, award, current, expected):
    sim = home(year=year, dla=dla, pip=current, weeks=1)
    sim.set_input("pip_at_reassessment_weekly", year, [award])
    assert sim.calculate(PAYMENT, year)[0] == pytest.approx(expected)
    assert sim.calculate("pip", year)[0] == pytest.approx(current * 52)


def test_half_year_pip_receipts():
    sim = home(weeks=26)
    sim.set_input("pip", 2025, [2139.80])
    sim.set_input("pip_at_reassessment_weekly", 2025, [82.30])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(1120.08, abs=0.001)
    assert sim.calculate("pip", 2025)[0] == pytest.approx(2139.80)


def test_zero_reassessment_award_excludes_part_three():
    sim = home()
    sim.set_input("pip_at_reassessment_weekly", 2025, [0])
    assert sim.calculate(PAYMENT, 2025)[0] == 0


@pytest.mark.parametrize("previous, remaining", [(26, 27), (53, 0), (10, 30)])
def test_one_year_limit_across_april(previous, remaining):
    # At most 53 weekly award dates, including a partial boundary week.
    sim = home(weeks=30)
    sim.set_input("region", 2024, ["NORTHERN_IRELAND"])
    sim.set_input("pre_transfer_dla_weekly", 2024, [139.75])
    sim.set_input("pip_at_reassessment_weekly", 2024, [82.30])
    sim.set_input("pip", 2024, [82.30 * 52])
    sim.set_input("ni_pip_supplementary_payment_weeks", 2024, [previous])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(remaining * 43.08)
    assert sim.calculate(PAYMENT, 2024)[0] == pytest.approx(previous * 43.08)


# A move from £139.75 of DLA to £82.30 of PIP pays £43.08 a week.
WEEKLY = 43.08
MOVE = {"pre_transfer_dla_weekly": 139.75, "pip_at_reassessment_weekly": 82.30}


def moved(*people, way="situation", reform=None):
    """People who moved from DLA to PIP. Each is the weeks entered by tax year,
    and nothing else is entered after the first year of any of them."""
    years = sorted({year for weeks in people for year in weeks})
    first = min(years, default=2025)
    facts = {"age": 40, "pip": 82.30 * 52, **MOVE}
    if way == "data frame":
        ids = list(range(len(people)))
        table = pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                **{name: [value] * len(ids) for name, value in facts.items()},
            }
        )
        if years:
            table[WEEKS] = [weeks.get(first, 0) for weeks in people]
        household = pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "NORTHERN_IRELAND",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        )
        dataset = extend_single_year_dataset(
            UKSingleYearDataset(
                person=table,
                benunit=pd.DataFrame({"benunit_id": ids}),
                household=household,
                fiscal_year=first,
            ),
            parameters,
        )
        for year in years[1:]:
            dataset[year].person[WEEKS] = [weeks.get(year, 0) for weeks in people]
        return Simulation(dataset=dataset, reform=reform)
    names = [str(i) for i in range(len(people))]
    entered = {
        name: {
            fact: {first: value}
            for fact, value in {**facts, "person_id": int(name)}.items()
        }
        for name in names
    }
    if way == "situation":
        for name, weeks in zip(names, people):
            entered[name][WEEKS] = dict(weeks)
    sim = Simulation(
        situation={
            "people": entered,
            "benunits": {
                name: {"members": [name], "benunit_id": {first: int(name)}}
                for name in names
            },
            "households": {
                name: {
                    "members": [name],
                    "household_id": {first: int(name)},
                    "region": {first: "NORTHERN_IRELAND"},
                }
                for name in names
            },
        },
        reform=reform,
    )
    if way == "set_input":
        for year in years:
            sim.set_input(WEEKS, year, [weeks.get(year, 0) for weeks in people])
    return sim


def weeks_paid(sim, years):
    """Each year's payment in weeks at £43.08, one list of people per year."""
    paid = {year: np.asarray(sim.calculate(PAYMENT, year)) / WEEKLY for year in years}
    for year, weeks in paid.items():
        np.testing.assert_allclose(weeks, np.rint(weeks), atol=1e-4)
    return {year: np.rint(weeks).astype(int).tolist() for year, weeks in paid.items()}


@pytest.mark.parametrize("way", ["situation", "set_input", "data frame"])
@pytest.mark.parametrize("latest_first", [False, True])
@pytest.mark.parametrize(
    "entered, due",
    [
        # Nothing entered for a later year: nothing is paid in it.
        ({2025: 26}, {2025: 26}),
        ({2025: 52}, {2025: 52}),
        ({2025: 26, 2026: 26}, {2025: 26, 2026: 26}),
        ({2025: 10, 2026: 42}, {2025: 10, 2026: 42}),
        ({2023: 12, 2024: 40}, {2023: 12, 2024: 40}),
        # The second year pays the dates the first year left, up to 53 in all.
        ({2025: 26, 2026: 27}, {2025: 26, 2026: 27}),
        ({2025: 26, 2026: 28}, {2025: 26, 2026: 27}),
        ({2025: 53, 2026: 1}, {2025: 53}),
        # One year from any start ends in the next tax year, not the one after.
        ({2024: 10, 2025: 10, 2026: 10}, {2024: 10, 2025: 10}),
        ({2024: 1, 2026: 10}, {2024: 1}),
        ({2023: 1, 2027: 10}, {2023: 1}),
        # A number below nil counts as nil.
        ({2024: -5, 2025: -5, 2026: 53}, {2026: 53}),
    ],
)
def test_one_year_limit_over_several_years(way, latest_first, entered, due):
    years = range(min(entered), 2029)
    sim = moved(entered, way=way)
    paid = weeks_paid(sim, reversed(years) if latest_first else years)
    assert paid == {year: [due.get(year, 0)] for year in years}


@pytest.mark.parametrize(
    "entered, due",
    [
        # 2021-22 holds 10 dates, so 54 entered there use up 10 of the 53.
        ({2021: 54, 2022: 43}, {2021: 10, 2022: 43}),
        ({2021: 54, 2022: 44}, {2021: 10, 2022: 43}),
        # 2020-21 holds none, so weeks entered there use up none.
        ({2020: 20, 2021: 10, 2022: 43}, {2021: 10, 2022: 43}),
        ({2016: 60, 2017: 15}, {2016: 38, 2017: 15}),
        ({2016: 60, 2017: 16}, {2016: 38, 2017: 15}),
    ],
)
def test_more_weeks_than_a_year_holds(entered, due):
    years = range(min(entered), 2025)
    assert weeks_paid(moved(entered), years) == {
        year: [due.get(year, 0)] for year in years
    }


@pytest.mark.parametrize("way", ["situation", "set_input", "data frame"])
def test_each_person_has_a_year_of_their_own(way):
    sim = moved({2025: 26, 2026: 26}, {2026: 30, 2027: 30}, {2027: 52}, {}, way=way)
    assert weeks_paid(sim, range(2025, 2029)) == {
        2025: [26, 0, 0, 0],
        2026: [26, 30, 0, 0],
        2027: [0, 23, 52, 0],
        2028: [0, 0, 0, 0],
    }


def weekly_dates(start):
    """The number of weekly award dates in each tax year of a payment that
    starts on ``start`` and ends one year after that day (regulation 11). None
    falls between 31 March 2020 and 31 January 2022 or after 31 March 2028."""
    dates = [start + timedelta(weeks=week) for week in range(54)]
    return Counter(
        day.year - (day < date(day.year, 4, 6))
        for day in dates
        if day <= start.replace(year=start.year + 1)
        and not date(2020, 3, 31) <= day <= date(2022, 1, 31)
        and day <= date(2028, 3, 31)
    )


@pytest.mark.parametrize("way", ["set_input", "data frame"])
def test_every_date_of_a_real_award_is_paid(way):
    # A move on every 13th day of the scheme, and on each side of 6 April.
    starts = [
        date(2016, 7, 20) + timedelta(days=13 * step)
        for step in range((date(2028, 3, 31) - date(2016, 7, 20)).days // 13)
    ]
    starts += [date(2025, 4, 5), date(2025, 4, 6), date(2028, 3, 31)]
    people = [weekly_dates(start) for start in starts]
    years = range(2016, 2029)
    assert weeks_paid(moved(*people, way=way), years) == {
        year: [dates[year] for dates in people] for year in years
    }


def test_weeks_entered_or_removed_after_a_calculation():
    sim = moved({2026: 30})
    assert weeks_paid(sim, [2026]) == {2026: [30]}
    sim.set_input(WEEKS, 2025, [26])
    sim.set_input("region", 2025, ["NORTHERN_IRELAND"])
    assert weeks_paid(sim, [2026, 2027]) == {2026: [27], 2027: [0]}
    sim.delete_arrays(WEEKS, 2025)
    assert weeks_paid(sim, [2026]) == {2026: [30]}


def test_branches_and_clones_count_their_own_weeks():
    sim = moved({2025: 26})
    branch, clone = sim.get_branch("later"), sim.clone()
    branch.set_input(WEEKS, 2026, [30])
    clone.set_input(WEEKS, 2025, [40])
    clone.set_input(WEEKS, 2026, [30])
    years = [2025, 2026, 2027]
    assert weeks_paid(branch, years) == {2025: [26], 2026: [27], 2027: [0]}
    assert weeks_paid(clone, years) == {2025: [40], 2026: [13], 2027: [0]}
    assert weeks_paid(sim, years) == {2025: [26], 2026: [0], 2027: [0]}


@pytest.mark.parametrize("way", ["situation", "data frame"])
def test_a_reform_of_the_rate_keeps_the_limit(way):
    rate = {"gov.dfc.pip_supplementary_payment.rate": {"2025-01-01.2100-12-31": 1}}
    reform = Reform.from_dict(rate, country_id="uk")
    reformed = moved({2025: 26, 2026: 30}, way=way, reform=reform)
    for year, weeks in {2025: 26, 2026: 27, 2027: 0}.items():
        paid = reformed.calculate(PAYMENT, year)[0]
        assert paid == pytest.approx(57.45 * weeks, abs=0.001), year


@pytest.mark.parametrize("way", ["situation", "data frame"])
def test_neutralized_weeks_pay_nothing(way):
    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(WEEKS)

    sim = moved({2025: 26, 2026: 26}, way=way, reform=Neutralize)
    assert weeks_paid(sim, [2025, 2026]) == {2025: [0], 2026: [0]}


@pytest.mark.parametrize("way", ["situation", "set_input", "data frame"])
def test_an_exported_frame_reloads_to_the_same_payments(way):
    sim = moved({2025: 26, 2026: 30}, {2025: 52}, way=way)
    reloaded = Simulation(dataset=sim.to_input_dataframe())
    due = {2025: [26, 52], 2026: [27, 0], 2027: [0, 0], 2028: [0, 0]}
    assert weeks_paid(sim, due) == due
    assert weeks_paid(reloaded, due) == due


def test_a_one_year_export_keeps_its_own_weeks_and_names_the_earlier_ones(tmp_path):
    sim = moved({}, way="data frame")
    sim.set_input(WEEKS, 2025, [26])
    sim.set_input(WEEKS, 2026, [30])
    assert weeks_paid(sim, [2025, 2026, 2027]) == {2025: [26], 2026: [27], 2027: [0]}

    path = str(tmp_path / "moved.h5")
    UKSingleYearDataset.from_simulation(sim, 2025).save(path)
    reloaded = Simulation(dataset=UKSingleYearDataset(path))
    assert weeks_paid(reloaded, [2025, 2026]) == {2025: [26], 2026: [0]}

    # A dataset for 2026-27 alone cannot hold the 26 weeks paid in 2025-26, so
    # it pays all 30 entered. The export names the weeks it leaves out.
    with pytest.warns(InputLeftOutWarning, match=rf"{WEEKS} \(2025\)"):
        later = UKSingleYearDataset.from_simulation(sim, 2026)
    assert weeks_paid(Simulation(dataset=later), [2026, 2027]) == {
        2026: [30],
        2027: [0],
    }


@pytest.mark.parametrize("paired", [False, True])
@pytest.mark.parametrize(
    "dla,award,weeks,repeat_dla,expected",
    [
        (184.30, 28.70, 52, False, 6068.40),
        (148.40, 137.25, 26, True, 217.36),
        (148.40, 0, 26, True, 0),
    ],
)
def test_staggered_awards(paired, dla, award, weeks, repeat_dla, expected):
    first = {
        "age": {2024: 40},
        "pre_transfer_dla_weekly": {2024: dla},
        "pip_at_reassessment_weekly": {2024: award},
        "pip": {2025: 139.60 * 26},
        WEEKS: {2024: 1, 2025: weeks},
    }
    if repeat_dla:
        first["pre_transfer_dla_weekly"][2025] = dla
    people = {"first": first}
    if paired:
        people["second"] = {
            "age": {2025: 45},
            "pre_transfer_dla_weekly": {2025: 100},
            "pip_at_reassessment_weekly": {2025: 73.90},
            WEEKS: {2025: 1},
        }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {key: {"members": [key]} for key in people},
            "households": {
                key: {"members": [key], "region": {2025: "NORTHERN_IRELAND"}}
                for key in people
            },
        }
    )
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "dla,pip,entered,expected",
    [
        (150.95, 139.60, True, 221.26),
        (150.95, 139.60, False, 0),
        (73.90, 73.90, False, 0),
    ],
)
def test_original_award_required(dla, pip, entered, expected):
    sim = home(dla=dla, pip=pip, weeks=26, award_entered=False)
    sim.set_input("pip", 2025, [pip * 26])
    if entered:
        sim.set_input("pip_at_reassessment_weekly", 2025, [pip])
    assert sim.calculate(PAYMENT, 2025)[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("at_build", [0, 1, 2])
def test_warn_for_earlier_weeks(at_build):
    entries = [(2025, 26), (2026, 30)]
    sim = moved(dict(entries[:at_build]), way="data frame")
    for year, weeks in entries[at_build:]:
        sim.set_input(WEEKS, year, [weeks])
    assert sim.calculate(PAYMENT, 2026)[0] == pytest.approx(1163.16)
    with pytest.warns(InputLeftOutWarning, match=rf"{WEEKS} \(2025\)"):
        later = UKSingleYearDataset.from_simulation(sim, 2026)
    assert Simulation(dataset=later).calculate(PAYMENT, 2026)[0] == pytest.approx(
        1292.40
    )
