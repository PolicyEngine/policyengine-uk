"""Annual boundaries and interactions of statutory parental pay."""

import numpy as np
import pytest
from policyengine_core.data import Dataset

from policyengine_uk import Simulation
from policyengine_uk.tests.test_statutory_parental_pay_calculated import (
    SMP,
    SPP,
    alone,
    father,
    mother,
    near,
    simulate,
    values,
)


def test_carried_allowance_prevents_full_and_partial_calculated_pay():
    # A positive allowance retains priority for the whole year.
    prior = {"maternity_allowance_reported": {2025: 7300.02}}
    sim = simulate(
        2026,
        alone(
            [
                mother(500, **prior),
                mother(500, later=32, **prior),
                {"age": 32, **prior},
            ]
        ),
    )
    full, partial, control = values(sim, "maternity_allowance", 2026)
    assert partial == control > 0
    assert full == control
    assert [full, partial, control] == pytest.approx([7527.03] * 3, abs=0.01)
    assert values(sim, SMP + "_received", 2026) == near([0, 0, 0])


def test_current_allowance_prevents_calculated_pay():
    # The year alone cannot distinguish two pregnancies.
    sim = simulate(2026, alone([mother(500, maternity_allowance_reported=7578.48)]))
    assert values(sim, "maternity_allowance", 2026) == near([7578.48])
    assert values(sim, SMP + "_received", 2026) == near([0])


def test_reenter_qualification_across_april():
    # Repeat the original year for continuing leave and use the new year for a new birth.
    sim = simulate(
        2025,
        alone(
            [
                mother(
                    125,
                    later={2025: 1, 2026: 32},
                    statutory_maternity_pay_qualifying_year={2025: 2025, 2026: 2025},
                ),
                mother(125, first=0, later={2026: 32}),
                mother(
                    125,
                    later={2025: 1, 2026: 32},
                    statutory_maternity_pay_qualifying_year={2025: 2025, 2026: 2026},
                ),
            ]
        ),
    )
    assert values(sim, SMP + "_received", 2025) == near([787.50, 0, 787.50])
    assert values(sim, SMP + "_received", 2026) == near([3600, 0, 0])


@pytest.mark.parametrize("payment,parent,weeks", [(SMP, mother, 39), (SPP, father, 2)])
def test_previous_limit(payment, parent, weeks):
    # SI 2001/1004 reg 10, 2014-15. Round each week's 90% upwards.
    sim = simulate(
        2015,
        alone(
            [
                parent(amount, **{payment + "_qualifying_year": 2014})
                for amount in (110.99, 111, 111.99)
            ]
        ),
    )
    assert values(sim, payment + "_received", 2015) == near(
        [0, 99.90 * weeks, 100.80 * weeks]
    )


@pytest.mark.parametrize(
    "payment,suffixes",
    [(SMP, ("_earnings_related_weeks", "_later_weeks")), (SPP, ("_paid_weeks",))],
)
def test_explicit_zero_or_negative_weeks(payment, suffixes):
    prior = {"age": 32, payment: 5000}
    none = [{payment + suffix: {2026: w} for suffix in suffixes} for w in (0, -1)]
    sim = simulate(2025, alone([{**prior, **weeks} for weeks in none] + [prior]))
    zero, negative, neighbour = values(sim, payment + "_received", 2026)
    assert neighbour > 5000
    assert zero == negative == 0


@pytest.mark.parametrize(
    "weeks",
    [{"_earnings_related_weeks": w} for w in (0, 3)]
    + [{"_later_weeks": w} for w in (0, 1, 33)],
)
def test_one_number_of_weeks_alone_keeps_the_earlier_amount(weeks):
    # Three of the first six weeks can fall in each tax year. With only a zero
    # for the later weeks, £2,700 this year (3 x 90% of £1,000) looks like nothing.
    facts = mother(1_000, first={}, later={}, **{SMP: 2_700})
    facts[SMP + "_qualifying_year"] = {2026: 2025}
    entry = {SMP + name: {2026: value} for name, value in weeks.items()}
    person, neighbour = values(
        simulate(2025, alone([{**facts, **entry}, {"age": 32, SMP: 2_700}])),
        SMP + "_received",
        2026,
    )
    assert person == neighbour > 2_700
    both = {SMP + "_earnings_related_weeks": {2026: 3}, SMP + "_later_weeks": {2026: 0}}
    simulation = simulate(2025, alone([{**facts, **both}]))
    assert values(simulation, SMP + "_received", 2026) == near([2_700])


def test_no_first_weeks_alone_does_not_end_the_leave():
    # £2,700 was paid last year. Zero of the first six weeks this year leaves open
    # how many of the 33 later weeks are due, so the earlier amount stays until
    # they are entered: 0, or 33 x £194.32.
    prior = mother(500, first={2026: 0}, later={}, **{SMP: 2_700})
    prior[SMP + "_qualifying_year"] = {2026: 2025}
    people = [
        prior,
        {**prior, SMP + "_later_weeks": {2026: 0}},
        {**prior, SMP + "_later_weeks": {2026: 33}},
        {"age": 32, SMP: 2_700},
    ]
    blank, none, all_later, neighbour = values(
        simulate(2025, alone(people)), SMP + "_received", 2026
    )
    assert blank == neighbour > 2_700
    assert none == 0
    assert all_later == pytest.approx(6_412.56, abs=0.01)


class Leave(Dataset):
    def __init__(self):
        self.file_path = None

    def load_dataset(self):
        base = dict(
            person_id=[1, 2],
            person_benunit_id=[1, 1],
            person_household_id=[1, 1],
            benunit_id=[1],
            household_id=[1],
            age=[32, 30],
            region=["LONDON"],
            household_weight=[1.0],
            rent=[0.0],
            council_tax=[0.0],
            tenure_type=["RENT_PRIVATELY"],
            statutory_maternity_pay=[0, 5000],
            statutory_maternity_pay_qualifying_year=[2025, 0],
            statutory_maternity_pay_average_weekly_earnings=[500, 500],
            statutory_maternity_pay_continuous_employment=[True, True],
            statutory_maternity_pay_earnings_related_weeks=[6, 0],
            statutory_maternity_pay_later_weeks=[10, 0],
        )
        data = {name: {"2025": np.array(row)} for name, row in base.items()}
        data[SMP + "_qualifying_year"]["2026"] = np.array([2025, 2026])
        data[SMP]["2026"] = np.array([0, 0])
        data[SMP + "_later_weeks"]["2026"] = np.array([23, 10])
        data[SMP + "_earnings_related_weeks"]["2026"] = np.array([0, 6])
        return data


def test_core_leave():
    sim = Simulation(dataset=Leave())
    assert values(sim, SMP + "_received", 2025) == near([4571.80, 5000])
    assert values(sim, SMP + "_received", 2026) == near([4469.36, 4643.20])


def test_scottish_school_age_passport():
    homes = [
        (
            "SCOTLAND",
            [
                [
                    mother(
                        500,
                        first=0,
                        later=w,
                        employment_income=9500,
                        private_pension_income=3000,
                        savings_interest_income=800,
                    ),
                    {"age": 34, "employment_income": 13000},
                    {"age": 5, "employment_income": 10},
                ]
            ],
        )
        for w in (0, 4)
    ]
    sim = simulate(2025, homes)
    earned = 22500 - 81.70 - (13000 - 52 * 241.73) * 0.08 - 12 * 684
    award = 12 * (628.10 + 292.81) - 3000 - earned * 0.55
    assert round(award, 2) == 254.18
    assert values(sim, "universal_credit", 2025) == near([award, 0])
    assert values(sim, "scottish_child_payment", 2025) == near([0, 0, 1411.80, 0, 0, 0])
    assert values(sim, "best_start_grant", 2025) == near([319.80, 0])


@pytest.mark.parametrize("wage, ni", [(9000, 0), (9500, 4.80)])
def test_scottish_paternity_passport_with_second_family(wage, ni):
    homes = [
        (
            "SCOTLAND",
            [
                [
                    father(120, weeks=w, employment_income=wage),
                    dict(
                        age=32,
                        employment_income=18000 - wage,
                        private_pension_income=3067.54,
                    ),
                    dict(age=5, date_of_birth=20160601),
                ],
                [dict(age=74, private_pension_income=3653.60)],
            ],
        )
        for w in [0, 1]
    ]
    sim = simulate(2021, homes)
    # Six months at 509.91 + 282.50 + 86.67 - 255.63 - 63% x (1500 - 515) = 2.90,
    # until the temporary increase ends. A week's paternity pay costs over 5.
    assert values(sim, "universal_credit", 2021) == near([17.40, 0, 0, 0])
    assert values(sim, "pension_credit", 2021) == near([0, 5555.60, 0, 5555.60])
    assert values(sim, "scottish_child_payment", 2021) == near(
        [0, 0, 270, 0, 0, 0, 0, 0]
    )
    assert values(sim, "best_start_grant", 2021) == near([252.50, 0, 0, 0])
    before, after = values(sim, "household_net_income", 2021)
    assert before - after == near(17.40 + 270 + 252.50 + ni - 108)


def test_later_core_weeks_without_an_amount():
    class WeeksOnly(Leave):
        def load_dataset(self):
            data = super().load_dataset()
            del data[SMP]["2026"]
            return data

    sim = Simulation(dataset=WeeksOnly())
    assert values(sim, SMP + "_received", 2026) == near([4469.36, 4643.20])
