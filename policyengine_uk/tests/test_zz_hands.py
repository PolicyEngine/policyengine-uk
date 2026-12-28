"""Throwaway: working-age traders who also have a private pension, on council tax reduction in Scotland and Wales."""
import pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import *

Y = 2026
V = "council_tax_reduction_working_age_unearned_income_tax"
HOMES = [(r, pp, t, g, kids, uc) for r in ("SCOTLAND", "WALES") for pp, t in ((13000, 2000), (9000, 6000), (15000, 3000), (8000, 9000)) for g in (1500, 4000) for kids, uc in ((0, True), (2, True), (0, False))]


class Off(Reform):
    def apply(self): self.neutralize_variable("gift_aid_charge")


def run(home, off=False, entry=None):
    r, pp, t, g, kids, uc = home
    P = {"a": {"age": 60, "private_pension_income": pp, "self_employment_income": t, "gift_aid": g}, "b": {"age": 58}, **{f"k{i}": {"age": 9 + i} for i in range(kids)}}
    if entry is not None: P["a"][V] = entry; P["b"][V] = 0
    ids = list(P)
    s = Simulation(situation=dict(people={i: {k: {Y: v} for k, v in d.items()} for i, d in P.items()},
        benunits={"u": {"members": ids, "is_married": {Y: True}, "would_claim_uc": {Y: uc}}},
        households={"h": {"members": ids, "region": {Y: r}, "council_tax": {Y: 1400}, "rent": {Y: 6000}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}}}), reform=Off if off else None)
    return [round(float(s.calculate(v, Y).sum()), 2) for v in ("income_tax", "universal_credit", "council_tax_reduction", "uc_income_tax_on_trade", V, "gift_aid_charge", "household_net_income")]


@pytest.mark.parametrize("part", range(8))
def test_hands(part):
    out = []
    for h in HOMES[part::8]:
        a, b = run(h, off=True), run(h)
        sheltered = min(12570, h[1] + h[2]) * 0.2
        left = max(0, b[5] - sheltered)
        c = run(h, entry=max(0, b[0] - left - b[3]))
        out.append(f"H5 {h} main {a} now {b} law {c} dMain {a[-1] - c[-1]:.2f} dNow {b[-1] - c[-1]:.2f}")
    pytest.fail(" ## ".join(out), pytrace=False)
