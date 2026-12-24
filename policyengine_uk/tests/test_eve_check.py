"""Throwaway look at households for the check of #3225."""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

A = "council_tax_reduction_local_working_age_child_amounts"
LEFT = {"age": 18, "current_education": "NOT_IN_EDUCATION", "is_before_child_benefit_terminal_date": True}
PLACED = {"age": 12, "is_placed_for_adoption": True}
WEEKLY = {2018: 66.90, 2019: 66.90, 2022: 70.80, 2025: 84.66}
HOMES = [
    ("NEWHAM", "LONDON", [LEFT, {"age": 7}, {"age": 4}]),
    ("NEWHAM", "LONDON", [PLACED, {"age": 7}, {"age": 1}, {"age": 0}]),
    ("NEWHAM", "LONDON", [{"age": 7}, {"age": 4}, {"age": 3}]),
    ("NEWHAM", "LONDON", [{"age": 7}, {"age": 4}, {"age": 3}, {"age": 1}]),
    ("NEWHAM", "LONDON", [{"age": 4}]),
    ("NEWHAM", "LONDON", []),
    ("KINGSTON_UPON_THAMES", "LONDON", [LEFT, {"age": 7}, {"age": 4}]),
    ("MERTON", "LONDON", [LEFT, {"age": 7}, {"age": 4}]),
    ("WESTMINSTER", "LONDON", [LEFT, {"age": 7}, {"age": 4}]),
    ("MAIDSTONE", "SOUTH_EAST", [LEFT, {"age": 7}, {"age": 4}]),
    ("CARDIFF", "WALES", [LEFT, {"age": 7}, {"age": 4}]),
    ("GLASGOW_CITY", "SCOTLAND", [LEFT, {"age": 7}, {"age": 4}]),
]


def simulate(year, reform=None):
    data = {"people": {}, "benunits": {}, "households": {}}
    for i, (la, region, children) in enumerate(HOMES):
        people = [{"age": 40, "private_pension_income": 17_000}, *children]
        names = [f"p{i}_{j}" for j in range(len(people))]
        for n, p in zip(names, people):
            data["people"][n] = {k: {year: v} for k, v in p.items()}
        data["benunits"][f"b{i}"] = {
            "members": names,
            "would_claim_uc": {year: False},
            "would_claim_council_tax_reduction": {year: True},
        }
        data["households"][f"h{i}"] = {
            "members": names,
            "region": {year: region},
            "local_authority": {year: la},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "council_tax": {year: 2_000},
            "savings": {year: 0},
        }
    kw = {"scenario": Scenario(parameter_changes=reform)} if reform else {}
    return Simulation(situation=data, **kw)


# In 2018 and 2019 the 3-, 4- and 7-year-olds were born before both councils' dates.
@pytest.mark.parametrize(
    "year, want",
    [
        (2018, [3, 1, 3, 3, 1, 0, 3, 3, 3, 0, 0, 0]),
        (2019, [3, 1, 3, 3, 1, 0, 3, 3, 3, 0, 0, 0]),
        (2022, [3, 1, 2, 2, 1, 0, 2, 3, 3, 0, 0, 0]),
        (2025, [3, 1, 2, 2, 1, 0, 2, 3, 3, 0, 0, 0]),
    ],
)
def test_named(year, want):
    s = simulate(year)
    assert np.round(s.calculate(A, year) / 52 / WEEKLY[year], 3).tolist() == want
    if year == 2025:
        assert s.calculate("council_tax_reduction", year)[0] == pytest.approx(1_600, abs=0.01)
        assert s.calculate("council_tax_reduction_applicable_amount", year)[0] == pytest.approx(17_993.56, abs=0.01)


SPAN = "2017-01-01.2030-12-31"
CTC = "gov.dwp.tax_credits.child_tax_credit.limit.child_count"


@pytest.mark.parametrize(
    "limit, want", [(np.inf, [3, 3, 3, 4, 1, 0, 2, 3, 3]), (3, [3, 2, 3, 3, 1, 0, 2, 3, 3])]
)
def test_ctc_limit_reform(limit, want):
    s = simulate(2025, {CTC: {SPAN: limit}})
    assert np.round(s.calculate(A, 2025) / 52 / 84.66, 3).tolist()[:9] == want
