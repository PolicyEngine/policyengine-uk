"""Throwaway: main's amounts, which count every lodger, against the new ones."""
import random

import numpy as np

from policyengine_uk.tests.test_severe_disability_premium_lodgers import YEAR, draw_home, simulate


def test_only_homes_with_a_payer_move(monkeypatch):
    draw = random.Random(5)
    homes = [draw_home(draw) for _ in range(1500)]
    s = simulate(*homes)
    formula = s.tax_benefit_system.get_variable("housing_benefit_severe_disability_premium").get_formula(YEAR)
    seen = []
    real = formula.__globals__["_premium_counting_lodgers"]

    def recorded(*args):
        result = real(*args)
        seen.append(np.asarray(result[1]))
        return result

    monkeypatch.setitem(formula.__globals__, "_premium_counting_lodgers", recorded)
    hb = np.asarray(s.calculate("housing_benefit_severe_disability_premium", YEAR))
    main_hb = seen[0]
    assert len(main_hb) == len(hb)
    shared = np.asarray(s.calculate("severe_disability_premium", YEAR))
    income_support = np.asarray(s.calculate("income_support_severe_disability_premium", YEAR))
    assert (hb >= main_hb - 0.01).all()
    assert (income_support >= shared - 0.01).all()
    row = up = 0
    for families, _ in homes:
        rows = slice(row, row + len(families))
        row += len(families)
        moved = (abs(hb[rows] - main_hb[rows]) > 0.01).any() or (abs(income_support[rows] - shared[rows]) > 0.01).any()
        payer = any(p.get("rent_paid_as_lodger", 0) > 0 and p.get("householder_rent_agreement_type") != "NON_COMMERCIAL" for people, _ in families for p in people)
        up += moved
        assert payer or not moved, families
    assert up > 100, up
