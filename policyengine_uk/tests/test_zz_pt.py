from policyengine_uk import Simulation

Y = 2026


def run(ed, ft, tenure="OWNED_OUTRIGHT", pay=31200):
    son = {"age": 39, "employment_income": pay, "weekly_hours": 35}
    if ed:
        son["current_education"] = ed
    if ft is not None:
        son["is_in_full_time_education"] = ft
    own = {"age": 72, "state_pension": 10400, "is_household_head": True}
    home = {"region": "LONDON", "tenure_type": tenure}
    unit = {"claims_all_entitled_benefits": True}
    if tenure == "OWNED_OUTRIGHT":
        unit["pension_credit_eligible_housing_costs"] = 2080
    else:
        home["rent"] = 7800
    f = lambda d: {k: {Y: v} for k, v in d.items()}
    s = Simulation(situation={
        "people": {"o": f(own), "s": f(son)},
        "benunits": {"a": {"members": ["o"], **f(unit)}, "b": {"members": ["s"], **f({"claims_all_entitled_benefits": False, "would_claim_uc": False})}},
        "households": {"h": {"members": ["o", "s"], **f(home)}},
    })
    return "pc=%.2f hb=%.2f" % (float(s.calculate("pension_credit", Y).sum()) / 52, float(s.calculate("housing_benefit", Y).sum()) / 52)


def test_print():
    out = []
    for tenure in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"):
        for ed in (None, "NOT_IN_EDUCATION", "TERTIARY", "POST_SECONDARY"):
            for ft in (None, False, True):
                out.append(f"ZZ {tenure[:4]} {ed} ft={ft} {run(ed, ft, tenure)}")
    raise AssertionError("\n" + "\n".join(out))
