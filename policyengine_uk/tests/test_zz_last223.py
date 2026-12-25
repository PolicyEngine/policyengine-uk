"""Throwaway probe."""
import random
import warnings

import pytest

from policyengine_uk import Simulation

W = "gov.hmrc.minimum_wage."
A = "gov.dwp.universal_credit.work_requirements."
TOP = W + "non_apprentice[4].amount"
REGIONS = ("NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def sim(families, year, reform=None, rent=7800):
    warnings.simplefilter("ignore")
    people, ben, hh = {}, {}, {}
    for n, fam in enumerate(families):
        names = []
        for k, p in enumerate(fam):
            people[f"p{n}_{k}"] = {a: {year: b} for a, b in p.items()}
            names.append(f"p{n}_{k}")
        ben[f"b{n}"] = {"members": names, "would_claim_uc": {year: True}}
        hh[f"h{n}"] = {
            "members": names,
            "region": {year: REGIONS[n % 4]},
            "rent": {year: rent},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
        }
    return Simulation(
        situation={"people": people, "benunits": ben, "households": hh}, reform=reform
    )


def groups(families, year, reform=None):
    v = sim(families, year, reform).calculate("uc_work_related_group", year)
    return [getattr(x, "name", str(x)) for x in v]


def one(pay, **k):
    return [{"age": 30, "employment_income": pay, **k}]


L, N, S = "LIGHT_TOUCH", "NO_REQUIREMENTS", "ALL_REQUIREMENTS"


def test_worked_household_and_report():
    s = sim([one(15000)] * 4, 2026)
    assert [round(float(x), 2) for x in s.calculate("universal_credit", 2026)] == [
        5023.02,
        5009.66,  # Scotland: 2,430 at 19%, 24.30 less tax
        5023.02,
        5023.02,
    ]
    assert groups([one(15000)] * 4, 2026) == [L] * 4
    assert groups([one(11830), one(12193.99), one(12194)], 2015) == [L, L, N]
    ap = lambda pay: [{"age": 20, "employment_income": pay, "is_apprentice": True}]
    assert groups([ap(4300), ap(5147.99), ap(5148)], 2015) == [L, L, N]
    assert groups([ap(5200), ap(5303.99), ap(5304)], 2016) == [L, L, N]
    y = lambda pay: [{"age": 22, "employment_income": pay}]
    assert groups([y(12192), y(12647.99), y(12648)], 2016) == [L, L, N]


def test_fractional_hours():
    h = lambda pay, x: one(pay, uc_expected_hours=x)
    assert groups([h(8819.99, 16.3), h(8820, 16.3), h(8820, 35.0)], 2023)[:2] == [L, N]
    assert groups([h(18083.99, 27.38), h(18084, 27.38)], 2026) == [L, N]


def test_zero_negative_and_order():
    fams = [
        one(0),
        one(-500),
        one(11891.99),
        one(11892),
        one(23123.99),
        one(23124),
        [{"age": 30, "employment_income": 0}, {"age": 30, "employment_income": 11892}],
        [{"age": 30, "employment_income": 0}, {"age": 30, "employment_income": 23124}],
    ]
    want = [S, S, S, L, L, N, S, L, L, N]
    got = groups(fams, 2026)
    assert got == want, got
    # Each family alone gives what it gives beside the others.
    place = 0
    for fam in fams:
        assert groups([fam], 2026) == want[place : place + len(fam)]
        place += len(fam)


@pytest.mark.parametrize(
    "year,reform,pay,below,at",
    [
        # Threshold hours of the light touch test, one year.
        (2024, {A + "administrative_earnings_threshold.hours.single": {"2024": 12}}, 7128, S, L),
        # Calendar January to March leaves October as it was.
        (2016, {TOP: {"2016-01-01.2016-03-31": 9.0}}, 13104, L, N),
        (2026, {TOP: {"2026-01-01.2026-03-31": 15.0}}, 23124, L, N),
        # A calendar year and an open-ended key.
        (2016, {TOP: {"2016-01-01.2016-12-31": 9.0}}, 16380, L, N),
        (2016, {TOP: {"2015-01-01.2100-12-31": 9.0}}, 16380, L, N),
        # A cut.
        (2016, {TOP: {"2016": 6.0}}, 10920, L, N),
    ],
)
def test_reforms(year, reform, pay, below, at):
    assert groups([one(pay - 0.01), one(pay)], year, reform) == [below, at]


def test_apprentice_reforms():
    ap = lambda pay: [{"age": 20, "employment_income": pay, "is_apprentice": True}]
    for key in ("2016", "2016-01-01", "2016-01-01.2016-12-31", "2016-10-01.2016-12-31"):
        got = groups([ap(6239.99), ap(6240)], 2016, {W + "apprentice": {key: 4.0}})
        assert got == [L, N], (key, got)


@pytest.mark.parametrize("year", (2015, 2016, 2021, 2022, 2026))
def test_drawn_alone_and_together(year):
    draw = random.Random(year)
    fams = []
    for _ in range(12):
        fams.append(
            [
                {
                    "age": draw.randrange(18, 60),
                    "employment_income": round(draw.uniform(0, 26000), 2),
                    "self_employment_income": draw.choice((0, 0, -3000, 4000)),
                    "is_apprentice": draw.random() < 0.2,
                }
                for _ in range(draw.choice((1, 2)))
            ]
        )
    together = groups(fams, year)
    alone = [g for f in fams for g in groups([f], year)]
    assert together == alone
