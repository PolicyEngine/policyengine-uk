"""Throwaway: the homes that the description and the issue name, each alone."""
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

W, T, SP, PP, G, RAS = "employment_income", "self_employment_income", "state_pension", "private_pension_income", "gift_aid", "personal_pension_contributions"
CP = [{"age": 75, SP: 10004.35, PP: 6150.49, G: 2417.71}, {"age": 72, SP: 3892.94, PP: 2598.42}]
A = lambda **k: k
R = [  # name, married, people, unit inputs, home inputs, year, region
    ("w12570", 0, [{"age": 45, W: 12570, G: 1000}]), ("w13570", 0, [{"age": 45, W: 13570, G: 1000}]), ("w30000", 0, [{"age": 45, W: 30000, G: 1000}]),
    ("pc nogift", 0, [{"age": 72, SP: 11000}]), ("pc gift", 0, [{"age": 72, SP: 11000, G: 1000}]),
    ("trader nogift", 0, [{"age": 40, T: 12570}, {"age": 1}]), ("trader gift", 0, [{"age": 40, T: 12570, G: 1000}, {"age": 1}]),
    ("ma nogift", 1, [{"age": 45, PP: 12570}, {"age": 45, W: 20000}, {"age": 5}], {}, A(rent=9000)), ("ma gift", 1, [{"age": 45, PP: 12570, G: 1000}, {"age": 45, W: 20000}, {"age": 5}], {}, A(rent=9000)),
    ("1 nogift", 0, [{"age": 72, SP: 11000, W: 300}]), ("1 gift", 0, [{"age": 72, SP: 11000, W: 300, G: 1000}]), ("1 entered", 0, [{"age": 72, SP: 11000, W: 300, G: 1000, "legacy_means_test_deducted_income_tax": 250}]),
    ("1b nogift", 0, [{"age": 72, SP: 9000, T: 2000}]), ("1b gift", 0, [{"age": 72, SP: 9000, T: 2000, G: 1000}]), ("1b entered", 0, [{"age": 72, SP: 9000, T: 2000, G: 1000, "legacy_means_test_deducted_income_tax": 250}]),
    ("2 nogift", 0, [{"age": 50, W: 10000, RAS: 2000}]), ("2 gift", 0, [{"age": 50, W: 10000, RAS: 2000, G: 1000}]),
    ("3 gift", 1, CP, {}, A(rent=4719.98)), ("3 entered", 1, CP, {"council_tax_benefit": 978.49}, A(rent=4719.98)),
    ("3 taxes entered", 1, [{**CP[0], "council_tax_reduction_income_tax_on_other_counted_income": 604.43}, CP[1]], {}, A(rent=4719.98)),
    ("cgt", 0, [{"age": 45, "capital_gains": 13000, G: 7200}], {}, {}, 2024), ("cgt 1000", 0, [{"age": 45, "capital_gains": 13000, G: 7200, "capital_gains_tax": 1000}], {}, {}, 2024),
    ("cgt 1800", 0, [{"age": 45, "capital_gains": 13000, G: 7200, "capital_gains_tax": 1800}], {}, {}, 2024),
    ("eis", 1, [{"age": 45, W: 20000, G: 1000, "other_tax_credits": 1200}, {"age": 45}]), ("neg", 0, [{"age": 45, W: 55000, G: -1000}]), ("neg0", 0, [{"age": 45, W: 55000}]),
    ("early S nogift", 0, [{"age": 60, PP: 9000, T: 6000}], {}, A(rent=6000), 2026, "SCOTLAND"), ("early S gift", 0, [{"age": 60, PP: 9000, T: 6000, G: 6000}], {}, A(rent=6000), 2026, "SCOTLAND"),
    ("early W nogift", 0, [{"age": 60, PP: 9000, T: 6000}], {}, A(rent=6000), 2026, "WALES"), ("early W gift", 0, [{"age": 60, PP: 9000, T: 6000, G: 6000}], {}, A(rent=6000), 2026, "WALES"),
    ("early L nogift", 0, [{"age": 60, PP: 9000, T: 6000}], {}, A(rent=6000)), ("early L gift", 0, [{"age": 60, PP: 9000, T: 6000, G: 6000}], {}, A(rent=6000)),
]


class Off(Reform):
    def apply(self): self.neutralize_variable("gift_aid_charge")


@pytest.mark.parametrize("tag", ["own", "off"])
def test_hands(tag):
    out = []
    for name, m, ppl, *x in R:
        unit, home, y, reg = (x + [{}, {}, 2026, "LONDON"][len(x):])
        old, ids = ppl[0]["age"] >= 68, [f"p{i}" for i in range(len(ppl))]
        s = Simulation(situation=dict(people={i: {k: {y: v} for k, v in d.items()} for i, d in zip(ids, ppl)},
            benunits={"b": {"members": ids, "is_married": {y: bool(m)}, "would_claim_uc": {y: not old}, "would_claim_housing_benefit": {y: old}, "would_claim_pc": {y: old}, **{k: {y: v} for k, v in unit.items()}}},
            households={"h": {"members": ids, "region": {y: reg}, "council_tax": {y: 1400}, "tenure_type": {y: "RENT_FROM_COUNCIL" if home else "OWNED_OUTRIGHT"}, **{k: {y: v} for k, v in home.items()}}}), reform=Off if tag == "off" else None)
        g = lambda v: round(float(s.calculate(v, y).sum()), 2)
        try: out.append(f"HAND|{tag}|{name}|IT {g('income_tax')} CGT {g('capital_gains_tax')} UC {g('universal_credit')} PC {g('pension_credit')} HB {g('housing_benefit')} CTR {g('council_tax_reduction')} HNI {g('household_net_income')}")
        except Exception as e: out.append(f"HAND|{tag}|{name}|{type(e).__name__} {str(e)[:120]}")
    pytest.fail("\n".join(out), pytrace=False)
