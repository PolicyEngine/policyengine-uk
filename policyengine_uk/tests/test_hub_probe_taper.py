from policyengine_uk import Simulation

Y = 2021


def run(region, rent, ages, kids, pay=0, pension=0, children=None):
    p = {}
    for i, a in enumerate(ages):
        p[f"a{i}"] = {"age": {Y: a}}
    p["a0"]["employment_income"] = {Y: pay}
    p["a0"]["private_pension_income"] = {Y: pension}
    for i, a in enumerate(kids):
        p[f"c{i}"] = {"age": {Y: a}}
    m = list(p)
    home = {"members": m, "region": {Y: region}, "rent": {Y: rent}}
    home["tenure_type"] = {Y: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}
    s = Simulation(
        situation={
            "people": p,
            "benunits": {"b": {"members": m, "would_claim_uc": {Y: True}}},
            "households": {"h": home},
        }
    )
    names = ("universal_credit", "scottish_child_payment", "household_net_income")
    return [round(float(s.calculate(n, Y).sum()), 2) for n in names]


def test_probe():
    out = []
    for name, a in {
        "London 60,000 (law 3,133.09)": ("LONDON", 14_000, [35, 35], [8, 10], 60_000),
        "London 20,000 (law 18,631.45)": ("LONDON", 14_000, [35, 35], [8, 10], 20_000),
        "Scotland 63,000 (law 950.65+1,720)": ("SCOTLAND", 12_000, [35, 35], [1, 2, 3, 4], 63_000),
        "Scotland lone 28,000 (law SCP 860)": ("SCOTLAND", 0, [35], [1, 3], 28_000),
        "NI single 7,020 (law 268.50)": ("NORTHERN_IRELAND", 0, [40], [], 7_020),
        "single 60 pension 4,440 (law 247.44)": ("LONDON", 0, [60], [], 0, 4_440),
        "single 40 none (law 4,416.48)": ("LONDON", 0, [40], [], 0),
    }.items():
        out.append(f"CASE {name}: {run(*a)}")
    assert False, "\n" + "\n".join(out)
