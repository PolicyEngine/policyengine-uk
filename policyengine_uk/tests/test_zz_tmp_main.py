"""Throwaway: main's amounts, which count every lodger, against the new ones."""
import random

import numpy as np

from policyengine_uk.tests.test_severe_disability_premium_lodgers import YEAR, draw_home, simulate
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import _premium_counting_lodgers


def test_only_homes_with_a_payer_move():
    draw = random.Random(5)
    homes = [draw_home(draw) for _ in range(1500)]
    s = simulate(*homes)
    b = s.populations["benunit"]
    _, main_hb = _premium_counting_lodgers(b, s.persons.simulation.tax_benefit_system and __import__("policyengine_core.periods", fromlist=["period"]).period(YEAR), s.tax_benefit_system.get_parameters_at_instant)
    hb = np.asarray(s.calculate("housing_benefit_severe_disability_premium", YEAR))
    shared = np.asarray(s.calculate("severe_disability_premium", YEAR))
    income_support = np.asarray(s.calculate("income_support_severe_disability_premium", YEAR))
    assert (hb >= np.asarray(main_hb) - 0.01).all()
    assert (income_support >= shared - 0.01).all()
    row = up = 0
    for families, _ in homes:
        rows = slice(row, row + len(families))
        row += len(families)
        moved = (abs(hb[rows] - np.asarray(main_hb)[rows]) > 0.01).any() or (abs(income_support[rows] - shared[rows]) > 0.01).any()
        payer = any(p.get("rent_paid_as_lodger", 0) > 0 and p.get("householder_rent_agreement_type") != "NON_COMMERCIAL" for people, _ in families for p in people)
        up += moved
        assert payer or not moved, families
    assert up > 100, up
