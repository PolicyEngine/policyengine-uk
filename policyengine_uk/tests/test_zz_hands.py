"""Throwaway: the homes that the description and the issue name, each alone."""
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

W, T, SP, PP, G, RAS = "employment_income", "self_employment_income", "state_pension", "private_pension_income", "gift_aid", "personal_pension_contributions"
CP = [{"age": 75, SP: 10004.35, PP: 6150.49, G: 2417.71}, {"age": 72, SP: 3892.94, PP: 2598.42}]
A = lambda **k: k
R = [
    ('HB LO g0 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g0 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g0 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g2000 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g2000 w500 t0 e1', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500, 'legacy_means_test_deducted_income_tax': 500}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g2000 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB LO g2000 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000}], {}, {'rent': 8000}, 2026, 'LONDON'),
    ('HB SC g0 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g0 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g0 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g2000 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g2000 w500 t0 e1', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500, 'legacy_means_test_deducted_income_tax': 500}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g2000 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB SC g2000 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000}], {}, {'rent': 8000}, 2026, 'SCOTLAND'),
    ('HB NO g0 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g0 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g0 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 0}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g2000 w500 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g2000 w500 t0 e1', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'employment_income': 500, 'legacy_means_test_deducted_income_tax': 500}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g2000 w0 t500 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000, 'self_employment_income': 500}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
    ('HB NO g2000 w0 t0 e0', 0, [{'age': 74, 'state_pension': 12000, 'private_pension_income': 2000, 'gift_aid': 2000}], {}, {'rent': 8000}, 2026, 'NORTHERN_IRELAND'),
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
