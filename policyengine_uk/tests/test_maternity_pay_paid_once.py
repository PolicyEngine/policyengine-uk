"""Money paid for one birth is paid once in a household situation (#3286).

Statutory maternity pay lasts at most 52 weeks around the birth (SSCBA 1992 s.
165), Maternity Allowance the same (s. 35(2)), and statutory paternity pay two
weeks (s. 171ZE(2)). A Sure Start Maternity Grant is £500 for a birth (SI
2005/3061 reg. 5).

By hand, with a wage of £30,000 and an allowance of £12,570:
- £7,000 of maternity pay: (£37,000 - £12,570) x 20% = £4,886.
- without it: (£30,000 - £12,570) x 20% = £3,486.
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
YEARS = (2025, 2026, 2027)
SMP = "statutory_maternity_pay"
SPP = "statutory_paternity_pay"
MA = "maternity_allowance_reported"
GRANT = "ssmg_reported"


def families(mother=None, partner=None, region="LONDON", wage=30_000, reform=None):
    """A couple with the entries, and a second family with the same wage."""
    wages = {"age": {2025: 35}, "employment_income": dict.fromkeys(YEARS, wage)}
    return Simulation(
        situation={
            "people": {
                "mother": {**wages, **(mother or {})},
                "partner": {**wages, **(partner or {})},
                "neighbour": wages,
            },
            "benunits": {
                "one": {"members": ["mother", "partner"]},
                "two": {"members": ["neighbour"]},
            },
            "households": {
                "home": {"members": ["mother", "partner"], "region": {2025: region}},
                "next door": {"members": ["neighbour"], "region": {2025: region}},
            },
        },
        reform=reform,
    )


def values(simulation, name, years=YEARS):
    return {
        year: [round(float(v), 2) for v in simulation.calculate(name, year)]
        for year in years
    }


@pytest.mark.parametrize(
    "entry, received, amount",
    [
        (SMP, SMP, 7_000),
        (SPP, SPP, 374.36),
        (MA, "maternity_allowance", 7_000),
        (GRANT, "ssmg", 500),
    ],
)
def test_it_is_received_in_the_year_entered(entry, received, amount):
    simulation = families({entry: {2025: amount}})
    assert values(simulation, received) == {
        2025: [amount, 0, 0],
        2026: [0, 0, 0],
        2027: [0, 0, 0],
    }


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_maternity_pay_is_taxed_once(region):
    simulation = families({SMP: {2025: 7_000}}, region=region)
    assert values(simulation, "income_tax", (2025, 2026)) == {
        2025: [4_886, 3_486, 3_486],
        2026: [3_486, 3_486, 3_486],
    }


def test_after_the_year_a_family_is_as_if_nothing_was_entered():
    entries = {SMP: {2025: 7_000}, GRANT: {2025: 500}}
    for region in NATIONS:
        entered = families(entries, {SPP: {2025: 374.36}}, region, wage=9_000)
        never = families(region=region, wage=9_000)
        for name in ("universal_credit", "household_net_income"):
            later = values(entered, name, (2026, 2027))
            assert later == values(never, name, (2026, 2027))


def test_each_birth_and_each_partner_has_its_own_years():
    simulation = families(
        {SMP: {2025: 7_000, 2027: 5_000}}, {SPP: {2027: 380}, SMP: {2026: 0}}
    )
    assert values(simulation, SMP) == {
        2025: [7_000, 0, 0],
        2026: [0, 0, 0],
        2027: [5_000, 0, 0],
    }
    assert values(simulation, SPP)[2027] == [0, 380, 0]


def test_the_weeks_of_an_allowance_stop_with_it():
    """A lone parent on Income Support enters 20 weeks for 2022-23, and £6,700
    without weeks for 2023-24. At £172.48 that is 38.845 weeks, so £84.80 is due
    for the other 13.155: £1,115.54. The 20 weeks would give 32 x £84.80."""
    people = {
        "mother": {
            "age": {2022: 35},
            # An existing award identifies the claimant (SI 2014/1230 reg 6A).
            "income_support_reported": {2023: 1_000},
            MA: {2022: 3_000, 2023: 6_700},
            "maternity_allowance_weeks": {2022: 20},
        },
        "child": {"age": {2022: 3}},
    }
    claims = {"would_claim_IS": {2022: True}, "would_claim_uc": {2022: False}}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people), **claims}},
            "households": {"home": {"members": list(people)}},
        }
    )
    award = simulation.calculate("income_support", 2023)[0]
    assert award == pytest.approx(1_115.54, abs=0.01)


def test_a_reform_its_baseline_and_a_copy_pay_once():
    reform = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000}
    simulation = families({SMP: {2025: 7_000}}, reform=reform)
    for copy in (simulation, simulation.baseline, simulation.clone()):
        assert [values(copy, SMP)[year][0] for year in YEARS] == [7_000, 0, 0]


def test_in_a_dataset_this_years_mothers_stand_for_next_years():
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                SMP: [7_000.0],
                MA: [6_000.0],
                GRANT: [500.0],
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
            }
        ),
        fiscal_year=2025,
    )
    simulation = Simulation(dataset=dataset)
    # 2032 is the last projected year. Core serves 2034 from what is stored.
    for year in (2026, 2032, 2034):
        assert simulation.calculate(SMP, year)[0] > 7_000
        assert simulation.calculate(MA, year)[0] > 6_000
        assert simulation.calculate("ssmg", year)[0] == 500


def test_default_year_and_split_leave_in_two_families_sharing_a_home():
    people = {
        "one": {"age": {2025: 35}, SMP: 7000},
        "two": {
            "age": {2025: 29},
            SPP: {2025: 187.18, 2026: 194.32},
            SPP + "_weeks": {2025: 1, 2026: -1},
        },
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {"shared": {"members": list(people)}},
        }
    )
    for year, maternity, paternity in [
        (2025, 7000, 187.18),
        (2026, 0, 194.32),
        (2027, 0, 0),
    ]:
        assert sim.calculate(SMP + "_received", year) == pytest.approx(
            [maternity, 0], abs=0.01
        )
        assert sim.calculate(SPP + "_received", year) == pytest.approx(
            [0, paternity], abs=0.01
        )
    assert sim.calculate(SPP + "_weeks", 2026).tolist() == [-1, -1]


def test_monthly_entries_do_not_reach_the_next_year():
    sim = families({SMP: {f"2025-{month:02}": month * 100 for month in range(1, 13)}})
    # As on main, the January entry is read for the year starting in January.
    assert sim.calculate(SMP, 2025)[0] == pytest.approx(100, abs=0.01)
    assert sim.calculate(SMP, 2026)[0] == pytest.approx(0, abs=0.01)
