"""Throwaway: couples with a wide age gap. Always fails with a table."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "zz_x1"))
import zz_lib as z


def gap_lines():
    """a couple with one child: who owes the Child Benefit charge when the younger partner earns more"""
    hs, tags = [], []
    for gap in (15, 19, 21, 25):
        for tag, at, flags in (("nothing said", {}, {}), ("is_married", {"is_married": True}, {}), ("is_couple", {"is_couple": True}, {}), ("relation_type", {"relation_type": "COUPLE"}, {}), ("both is_parent", {"is_married": True}, {"is_parent": True}), ("claimant given", {"is_married": True}, {"is_claimant_or_partner": True})):
            a = {"age": 50, "employment_income": 20_000.0, **flags}
            b = {"age": 50 - gap, "employment_income": 90_000.0, **flags}
            c = {"age": 5, **({"is_claimant_or_partner": False} if "is_claimant_or_partner" in flags else {})}
            hs.append({"units": [{"people": [a, b, c], "at": {**at, "would_claim_child_benefit": True}}], "at": {"region": "LONDON"}})
            tags.append((gap, tag))
    lines = []
    for y in (2015, 2026):
        jobs = {(y, i): dict(homes=[h], year=y, vars=["CB_HITC", "child_benefit", "income_tax", "is_claimant_or_partner"]) for i, h in enumerate(hs)}
        # one home at a time, since a field set for one unit is defaulted for the others
        old, new = z.run_all(jobs)
        for i, t in enumerate(tags):
            o, n = old[y, i], new[y, i]
            lines.append(f"GAP {y} {t[0]} years, {t[1]}: charge old {o['CB_HITC'][1][:2].tolist()} new {n['CB_HITC'][1][:2].tolist()} CB {n['child_benefit'][1].round(2).tolist()} partner? {n['is_claimant_or_partner'][1][:2].tolist()}")
    return lines


def test_gap():
    pytest.fail("\n".join(gap_lines()), pytrace=False)
