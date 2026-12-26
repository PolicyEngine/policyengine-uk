TABLE = ["housing_benefit_applicable_income", "pension_credit_income", "housing_benefit", "pension_credit", "household_net_income"]


def hand_homes():
    def one(nation="ENGLAND", age=81, **p):
        return dict(nation=nation, fams=[[dict(age=age, is_claimant_or_partner=True, **p)]], couple=False, rent=20000, tax=0)

    def two(a, b, nation="ENGLAND"):
        return dict(nation=nation, fams=[[dict(is_claimant_or_partner=True, would_claim_marriage_allowance=True, **x) for x in (a, b)]], couple=True, rent=14000, tax=0)

    T, P, R, B = "self_employment_income", "private_pension_income", "property_income", "blind_persons_allowance"
    homes = {}
    for total in (15000, 20000, 27690, 27810, 27819, 27820, 27821, 27830, 29000):
        homes[f"81 trade 12000 total {total}"] = one(**{T: 12000, P: total - 12000})
        homes[f"70 trade 12000 total {total}"] = one(age=70, **{T: 12000, P: total - 12000})
    homes["81 trade 1 pension 20000"] = one(**{T: 1, P: 20000})
    homes["81 trade 0 pension 20000"] = one(**{T: 0, P: 20000})
    for nation in ("ENGLAND", "SCOTLAND", "NORTHERN_IRELAND"):
        for age in (81, 70):
            homes[f"{nation} blind {age} trade 11000"] = one(nation, age, **{T: 11000, B: 2290})
            homes[f"{nation} blind {age} trade 12000 with partner"] = two({"age": age, T: 12000, B: 2290}, {"age": 69}, nation)
            homes[f"{nation} blind {age} trade 14000 with partner"] = two({"age": age, T: 14000, B: 2290}, {"age": 69}, nation)
    homes["MCA 83 trade 14000 with partner"] = two({"age": 83, T: 14000, "married_couples_allowance": 8355}, {"age": 80})
    homes["NI worst"] = dict(two({"age": 80, "employment_income": 7500, T: 12400, "dividend_income": 5300}, {"age": 72, R: 4500}, "NORTHERN_IRELAND"))
    homes["pc couple"] = two({"age": 81, R: 10600}, {"age": 80, T: 12000})
    homes["pc couple giver trades"] = two({"age": 81, T: 10630}, {"age": 72, T: 13000})
    homes["pc couple giver trades and rents"] = two({"age": 81, T: 5000, R: 5600}, {"age": 72, T: 13000})
    homes["pc couple giver pension trades"] = two({"age": 81, T: 5000, P: 5600}, {"age": 72, T: 13000})
    homes["pc couple younger giver"] = two({"age": 72, P: 9000}, {"age": 81, T: 13000})
    homes["loss and pension"] = two({"age": 81, T: -3000, P: 14000}, {"age": 80, T: 12000})
    return homes


def test_hand():
    import pytest

    homes = hand_homes()
    sim_cols = []
    from policyengine_uk import Simulation

    sim = Simulation(situation=situation(list(homes.values()), 2015))
    for name in TABLE:
        sim_cols.append([round(float(x), 2) for x in sim.calculate(name, 2015)])
    out = [f"{k}: " + " ".join(str(c[i]) for c in sim_cols) for i, k in enumerate(homes)]
    text = " ; ".join(out)
    pytest.fail("\n".join(["HAND " + " ".join(TABLE)] + ["=" + text[k:k + 380] for k in range(0, len(text), 380)]), pytrace=False)


