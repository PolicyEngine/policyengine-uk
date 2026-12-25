import numpy as np
from policyengine_uk import Simulation

L = "support_for_mortgage_interest_loan"
K = L + "_capital"
D = "support_for_mortgage_interest_non_dependant_deductions"
HB = "housing_benefit"
C = "is_claimant_or_partner"


def out(home, year=2026, **hh):
    P, B, ids = {}, {}, []
    for f, (bu, members) in enumerate(home):
        m = [f"p{f}_{i}" for i in range(len(members))]
        P.update({n: {k: {year: v} for k, v in pp.items()} for n, pp in zip(m, members)})
        ids += m
        B[f"b{f}"] = {"members": m, **{k: {year: v} for k, v in bu.items()}}
    H = {"members": ids, **{k: {year: v} for k, v in {"tenure_type": "OWNED_WITH_MORTGAGE", **hh}.items()}}
    s = Simulation(situation={"people": P, "benunits": B, "households": {"h": H}})
    return [np.round(np.asarray(s.calculate(v, year), float), 2).tolist() for v in (D, L, HB)]


def test_probe():
    pc = {"age": 75, "private_pension_income": 5000.0}
    sis = {"age": 78, "private_pension_income": 2e4}
    nouc = {"would_claim_uc": False}
    got, want = {}, {}

    def case(name, home, deductions, loans, hb=None, **hh):
        d, l, h = out(home, **hh)
        got[name] = (d, l) if hb is None else (d, l, h)
        want[name] = (deductions, loans) if hb is None else (deductions, loans, hb)

    case(
        "UC and PC co-owners, grown son in one family",
        [
            ({K: 60_000, "would_claim_uc": True}, [{"age": 45, C: True}]),
            ({K: 60_000}, [{**pc, C: True}, {"age": 30, C: False}]),
        ],
        [530.4, 530.4],
        [2196.0, 1665.6],
    )
    case(
        "older sister is head, son in the owner's family",
        [({K: 1e5}, [{**pc, C: True}, {"age": 30, C: False}]), ({}, [{**sis, C: True}])],
        [2121.6, 0],
        [1538.4, 0],
    )
    for pay, hours, week in [
        (9984, 16, 46.85),
        (9983.99, 16, 20.40),
        (31460, 16, 131.45),
        (31459.99, 16, 119.85),
        (31460, 15, 20.40),
    ]:
        case(
            f"nephew earns {pay} at {hours} hours",
            [({K: 1e5}, [pc]), (nouc, [{"age": 40, "employment_income": pay, "weekly_hours": hours}])],
            [round(week * 52, 2), 0],
            [round(max(0, 3660 - week * 52), 2), 0],
        )
    son = (nouc, [{"age": 40}])
    case(
        "shared owner on Pension Credit",
        [({K: 1e5, "would_claim_housing_benefit": True}, [pc]), son],
        [0, 0],
        [3660, 0],
        [4939.2, 0],
        tenure_type="RENT_FROM_HA",
        rent=6000,
    )
    case(
        "no rent, tenure left as renting",
        [({K: 1e5, "would_claim_housing_benefit": True}, [pc]), son],
        [1060.8, 0],
        [2599.2, 0],
        [0, 0],
        tenure_type="RENT_PRIVATELY",
    )
    for r in ("SCOTLAND", "NORTHERN_IRELAND", "WALES"):
        case(
            "shared owner in " + r,
            [({K: 1e5, "would_claim_housing_benefit": True}, [pc]), son],
            [0, 0],
            [3660, 0],
            [4939.2, 0],
            tenure_type="RENT_FROM_HA",
            rent=6000,
            region=r,
        )
    d, l, h = out([({K: 1e5, "income_support": 4000.0, "would_claim_uc": False, "would_claim_housing_benefit": True}, [{"age": 45, "housing_benefit_reported": 4000.0}]), son], 2024, tenure_type="RENT_FROM_HA", rent=6000)
    print("LEGACY", d, l, h)
    if h[0] > 0:
        assert d == [0, 0]
    bad = {k: (got[k], want[k]) for k in got if not np.allclose(sum(map(list, got[k]), []), sum(map(list, want[k]), []), atol=0.011)}
    assert not bad and h[0] > 0, (bad, d, l, h)
