from policyengine_uk import Simulation


def test_print():
    out = []
    for esa in ({"esa_contrib_reported": 2484.30}, {"esa_contrib": 2484.30}):
        p = {"age": 39, "care_hours": 40, "would_claim_carers_allowance": True, "carer_support_payment_pre_overlap": 4495.40, "carer_support_payment": 2247.70, **esa}
        try:
            s = Simulation(situation={"people": {"a": {k: {2026: v} for k, v in p.items()}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2026: "SCOTLAND"}}}})
            out.append([list(esa), float(s.calculate("scottish_carer_supplement", 2026)[0]), float(s.calculate("household_net_income", 2026)[0])])
        except Exception as e:
            out.append([list(esa), repr(e)[:200]])
    raise AssertionError(out)
