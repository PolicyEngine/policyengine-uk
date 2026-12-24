import numpy as np, pytest
from policyengine_uk import Simulation
T = "discretionary_trust_payments"
VS = ["trading_loss", "trade_loss_relief_against_general_income", "personal_allowance", "taxable_rent_a_room_income", "earned_taxable_income", "taxable_property_income_after_allowances", "earned_income_tax", "property_income_tax", "rent_a_room_income_tax", "discretionary_trust_income_tax", "income_tax_reductions", "income_tax", "rent_a_room_income_tax_after_reductions", "legacy_means_test_deducted_income_tax", "pension_credit_employment_income_tax"]
def test_d():
    o = []
    base = [("NI loss", "NORTHERN_IRELAND", dict(private_pension_income=11000, self_employment_income=-3000)), ("NI plain", "NORTHERN_IRELAND", dict(private_pension_income=11000)), ("ENG loss", "ENGLAND", dict(private_pension_income=11000, self_employment_income=-3000)),
            ("SCO pay+loss", "SCOTLAND", dict(private_pension_income=11000, employment_income=9000, self_employment_income=-3000)), ("SCO pay", "SCOTLAND", dict(private_pension_income=11000, employment_income=9000)), ("ENG pay", "ENGLAND", dict(private_pension_income=11000, employment_income=9000))]
    for year in (2026, 2027, 2028):
        s = {"people": {}, "benunits": {}, "households": {}}; keys = []
        for i, (n, c, p) in enumerate(base):
            for j, t in enumerate((0, 1650, 16500)):
                k = f"{i}{j}"; keys.append((n, t))
                s["people"][f"a{k}"] = {a: {year: b} for a, b in dict(age=76, is_household_head=True, **p, **{T: t}).items()}
                s["people"][f"z{k}"] = {a: {year: b} for a, b in dict(age=30, is_household_head=False, rent_paid_as_lodger=9500., employment_income=9000.).items()}
                s["benunits"][f"u{k}"] = {"members": [f"a{k}"], "would_claim_uc": {year: False}, "would_claim_pc": {year: False}}; s["benunits"][f"v{k}"] = {"members": [f"z{k}"], "would_claim_uc": {year: False}}
                s["households"][f"h{k}"] = {"members": [f"a{k}", f"z{k}"], "country": {year: c}, "savings": {year: 0}, "council_tax": {year: 2000}}
        q = Simulation(situation=s); r = {v: np.asarray(q.calculate(v, year), float)[::2] for v in VS}
        o.append(f"== {year}: " + " | ".join(n for n, _, _ in base) + "  each t=0,1650,16500")
        for v in VS: o.append(f"{v[:44]}: " + " | ".join(" ".join(f"{x:.1f}" for x in r[v][3*i:3*i+3]) for i in range(len(base))))
    pytest.fail("\n" + "\n".join(o), pytrace=False)
