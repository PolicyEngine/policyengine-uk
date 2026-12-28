"""Throwaway: the homes that the description and the issue name, each alone."""
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

W, T, SP, PP, G, RAS = "employment_income", "self_employment_income", "state_pension", "private_pension_income", "gift_aid", "personal_pension_contributions"
CP = [{"age": 75, SP: 10004.35, PP: 6150.49, G: 2417.71}, {"age": 72, SP: 3892.94, PP: 2598.42}]
A = lambda **k: k
R = [
    ("S pp9000 t6000 g0 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g0 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g1000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g1000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g3000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g3000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g6000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp9000 t6000 g6000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g0 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g0 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g1000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g1000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g3000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g3000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g6000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp12000 t3000 g6000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g0 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g0 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g1000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g1000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g3000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g3000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g6000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "SCOTLAND"),
    ("S pp6000 t12000 g6000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "SCOTLAND"),
    ("W pp9000 t6000 g0 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g0 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g1000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g1000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g3000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g3000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g6000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp9000 t6000 g6000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g0 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g0 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g1000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g1000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g3000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g3000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g6000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp12000 t3000 g6000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g0 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g0 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g1000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g1000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g3000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g3000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g6000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "WALES"),
    ("W pp6000 t12000 g6000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "WALES"),
    ("L pp9000 t6000 g0 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g0 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g1000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g1000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g3000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g3000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g6000 uc0", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp9000 t6000 g6000 uc1", 1, [{"age": 60, PP: 9000, T: 6000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g0 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g0 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g1000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g1000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g3000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g3000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g6000 uc0", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp12000 t3000 g6000 uc1", 1, [{"age": 60, PP: 12000, T: 3000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g0 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g0 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 0}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g1000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g1000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 1000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g3000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g3000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 3000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g6000 uc0", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(0)}, A(rent=6000), 2026, "LONDON"),
    ("L pp6000 t12000 g6000 uc1", 1, [{"age": 60, PP: 6000, T: 12000, G: 6000}, {"age": 58}, {"age": 12}, {"age": 9}], {"would_claim_uc": bool(1)}, A(rent=6000), 2026, "LONDON"),
]


class Off(Reform):
    def apply(self): self.neutralize_variable("gift_aid_charge")


@pytest.mark.parametrize("part", [0, 1])
@pytest.mark.parametrize("tag", ["own", "off"])
def test_hands(tag, part):
    out = []
    for name, m, ppl, *x in R[part::2]:
        unit, home, y, reg = (x + [{}, {}, 2026, "LONDON"][len(x):])
        old, ids = ppl[0]["age"] >= 68, [f"p{i}" for i in range(len(ppl))]
        s = Simulation(situation=dict(people={i: {k: {y: v} for k, v in d.items()} for i, d in zip(ids, ppl)},
            benunits={"b": {"members": ids, "is_married": {y: bool(m)}, "would_claim_uc": {y: not old}, "would_claim_housing_benefit": {y: old}, "would_claim_pc": {y: old}, **{k: {y: v} for k, v in unit.items()}}},
            households={"h": {"members": ids, "region": {y: reg}, "council_tax": {y: 1400}, "tenure_type": {y: "RENT_FROM_COUNCIL" if home else "OWNED_OUTRIGHT"}, **{k: {y: v} for k, v in home.items()}}}), reform=Off if tag == "off" else None)
        g = lambda v: round(float(s.calculate(v, y).sum()), 2)
        try: out.append(f"HAND|{tag}|{name}|IT {g('income_tax')} CGT {g('capital_gains_tax')} UC {g('universal_credit')} PC {g('pension_credit')} HB {g('housing_benefit')} CTR {g('council_tax_reduction')} uT {g('uc_income_tax_on_trade')} HNI {g('household_net_income')}")
        except Exception as e: out.append(f"HAND|{tag}|{name}|{type(e).__name__} {str(e)[:120]}")
    pytest.fail("\n".join(out), pytrace=False)
