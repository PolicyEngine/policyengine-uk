"""Throwaway: a Scottish taxpayer in 2016-17 is an English one whose UK rates moved."""

import numpy as np
import pytest

from policyengine_uk import Simulation

UK = "gov.hmrc.income_tax.rates.uk[{}].rate"
SC = "gov.hmrc.income_tax.rates.scotland.rates[{}].rate"
Y = "2016-04-06.2017-04-05"
OUT = [
    "income_tax",
    "earned_income_tax",
    "property_income_tax",
    "savings_income_tax",
    "dividend_income_tax",
    "uc_income_tax_on_earnings",
    "uc_income_tax_on_trade",
    "carers_allowance_earnings",
    "esa_exempt_work_earnings",
    "pension_credit_self_employment_deductions",
    "personal_pension_contributions_tax",
    "marriage_allowance_appropriate_percentage",
]


def draw(n, seed=0):
    r = np.random.default_rng(seed)
    kinds = {
        "employment_income": [0, 11_000, 20_000, 43_000, 44_000, 60_000, 99_000, 123_000, 170_000],
        "self_employment_income": [0, 0, 0, 9_000, 30_000],
        "property_income": [0, 0, 5_000, 14_000, 40_000],
        "savings_interest_income": [0, 0, 400, 1_500, 6_000, 40_000],
        "dividend_income": [0, 0, 779, 5_500, 40_000],
        "employer_pension_contributions": [0, 0, 0, 42_000],
    }
    return {k: r.choice(v, n) + (r.integers(0, 900, n) if k == "employment_income" else 0) for k, v in kinds.items()}


def run(country, people, reform, year=2016):
    n = len(people["employment_income"])
    sim = Simulation(
        situation={
            "people": {f"p{i}": {"age": {year: 45}, **{k: {year: float(v[i])} for k, v in people.items()}} for i in range(n)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
            "households": {f"h{i}": {"members": [f"p{i}"], "country": {year: country}} for i in range(n)},
        },
        reform=reform or None,
    )
    return {v: np.asarray(sim.calculate(v, year), dtype=float) for v in OUT}


def same(a, b):
    for v in OUT:
        d = np.abs(a[v] - b[v])
        assert d.max() <= 0.02, (v, int(d.argmax()), a[v][d.argmax()], b[v][d.argmax()])


CASES = {
    "nothing": ({}, {}),
    "uk basic": ({UK.format(0): 0.22}, {UK.format(0): 0.22}),
    "uk all": ({UK.format(0): 0.17, UK.format(1): 0.45, UK.format(2): 0.5},) * 2,
    "scottish": (
        {SC.format(1): 0.21, SC.format(3): 0.41, SC.format(4): 0.46},
        {UK.format(0): 0.21, UK.format(1): 0.41, UK.format(2): 0.46},
    ),
    "scottish cut": (
        {SC.format(1): 0.12, SC.format(3): 0.4, SC.format(4): 0.45},
        {UK.format(0): 0.12},
    ),
    "both": (
        {UK.format(0): 0.22, SC.format(1): 0.21, SC.format(4): 0.5},
        {UK.format(0): 0.23, UK.format(2): 0.5},
    ),
    "scottish limits": ({"gov.hmrc.income_tax.rates.scotland.rates[3].threshold": 160_000}, {}),
}


@pytest.mark.parametrize("case", CASES)
def test_scottish_2016_equals_english_at_the_same_rates(case):
    people = draw(150)
    s, e = ({k: {Y: v} for k, v in c.items()} for c in CASES[case])
    same(run("SCOTLAND", people, s), run("ENGLAND", people, e))


@pytest.mark.parametrize("country", ["WALES", "NORTHERN_IRELAND"])
def test_scottish_rates_reach_no_one_else(country):
    people = draw(60, 1)
    s = {SC.format(1): {Y: 0.3}}
    same(run(country, people, s), run("ENGLAND", people, {}))


@pytest.mark.parametrize("reform", [{SC.format(1): {"2015-04-06.2016-04-05": 0.3}}, {}])
def test_2015(reform):
    people = draw(60, 2)
    same(run("SCOTLAND", people, reform, 2015), run("ENGLAND", people, {}, 2015))


def test_one_person_of_each_country_in_one_simulation():
    y = 2016
    sim = Simulation(
        situation={
            "people": {c: {"age": {y: 40}, "employment_income": {y: 44_000}} for c in ["a", "b", "c", "d"]},
            "benunits": {c: {"members": [c]} for c in ["a", "b", "c", "d"]},
            "households": {
                c: {"members": [c], "country": {y: n}}
                for c, n in zip("abcd", ["SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"])
            },
        },
        reform={SC.format(1): {Y: 0.21}},
    )
    assert sim.calculate("income_tax", y).tolist() == pytest.approx([7_120, 6_800, 6_800, 6_800])
