import numpy as np
from policyengine_uk import Simulation

L = "support_for_mortgage_interest_loan"
E = "support_for_mortgage_interest_eligible"
K = L + "_capital"
I = "support_for_mortgage_interest_insurance_payments"
M = "support_for_mortgage_interest_months_on_benefit"
D = "support_for_mortgage_interest_non_dependant_deductions"


def sim(homes, year, reform=None):
    P, B, H = {}, {}, {}
    for h, (hh, home) in enumerate(homes):
        ids = []
        for f, (bu, members) in enumerate(home):
            m = []
            for i, pp in enumerate(members):
                n = f"p{h}_{f}_{i}"
                P[n] = {k: {year: v} for k, v in pp.items()}
                m.append(n)
            ids += m
            B[f"b{h}_{f}"] = {"members": m, **{k: {year: v} for k, v in bu.items()}}
        H[f"h{h}"] = {
            "members": ids,
            **{k: {year: v} for k, v in {"tenure_type": "OWNED_WITH_MORTGAGE", **hh}.items()},
        }
    return Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)


def out(homes, year, reform=None, names=(D, L, E)):
    s = sim(homes, year, reform)
    return {v[-30:]: np.round(np.asarray(s.calculate(v, year), float), 3).tolist() for v in names}


def test_probe():
    rows = []
    uc = lambda **k: ({}, [({"would_claim_uc": True, K: 18854.63, M: 0, **k}, [{"age": 40}])])
    rows.append(("F1", out([uc(), uc(**{I: 405.47}), uc(**{I: 405.46}), uc(**{I: 405.48})], 2023)))
    pc = {"age": 75, "private_pension_income": 5000.0}
    sis = {"age": 78, "private_pension_income": 2e4}
    own = lambda **k: ({K: 1e5, **k}, [pc])
    head = {"is_household_head": True}
    rows.append(("F2 none", out([({}, [own(), ({}, [sis])])], 2026)))
    rows.append(("F2 owner", out([({}, [({K: 1e5}, [{**pc, **head}]), ({}, [sis])])], 2026)))
    rows.append(("F2 sister", out([({}, [own(), ({}, [{**sis, **head}])])], 2026)))
    rows.append(
        (
            "F3",
            out(
                [({}, [({K: 1e5, "would_claim_uc": True}, [{"age": 40, "employment_income": 6000}])])],
                2026,
                names=("universal_credit", "uc_maximum_amount", "uc_income_reduction", L),
            ),
        )
    )
    hb = (D, L, "housing_benefit", "housing_benefit_non_dep_deductions", "pension_credit")
    son = {"age": 40}
    rents = [
        ({"tenure_type": t, "rent": 6000}, [own(would_claim_housing_benefit=True), ({"would_claim_uc": False}, [son])])
        for t in ("RENT_FROM_HA", "OWNED_WITH_MORTGAGE")
    ]
    rows.append(("shared owner", out(rents, 2026, names=hb)))
    three = (
        {},
        [
            ({K: 50_000}, [pc]),
            ({K: 30_000}, [{**pc, "age": 77}]),
            ({K: 20_000}, [{**pc, "age": 79}, {"age": 72}]),
            ({"would_claim_uc": False}, [{"age": 40, "weekly_hours": 35, "employment_income": 30_000}]),
            ({"would_claim_uc": False}, [{"age": 50}]),
        ],
    )
    many = [three, ({}, [own(), ({}, [sis])]), uc(), ({}, [({}, [sis]), own()])]
    for y in (2018, 2021, 2024, 2026, 2029):
        rows.append((y, out(many, y)))
    for r in ("SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        rows.append((r, out([({**h, "region": r}, f) for h, f in many], 2026)))
    st = lambda **k: ({}, [own(), ({"would_claim_uc": False}, [{"age": 19, **k}])])
    rows.append(
        (
            "19yo: plain, student, 17, uc",
            out(
                [
                    st(),
                    st(current_education="TERTIARY"),
                    st(age=17),
                    ({}, [own(), ({"would_claim_uc": True}, [{"age": 22}])]),
                    ({}, [own(), ({"would_claim_uc": True}, [{"age": 25}])]),
                    ({}, [({K: 1e5}, [{**pc, "adp_daily_living": 4000}]), ({}, [sis])]),
                    ({}, [({K: 1e5}, [{**pc, "pip_dl": 4000}]), ({}, [sis])]),
                    ({}, [({K: 1e5}, [pc]), ({}, [{**sis, "private_pension_income": 1000}])]),
                ],
                2026,
            ),
        )
    )
    # one owner on UC, one on Pension Credit; a grown son in an owner's own family
    mix = (
        {},
        [
            ({K: 60_000, "would_claim_uc": True}, [{"age": 45}]),
            ({K: 60_000}, [pc, {"age": 30, "is_claimant_or_partner": False}]),
        ],
    )
    rows.append(("mix", out([mix], 2026)))
    r = {"gov.dwp.support_for_mortgage_interest.standard_interest_rate": {"2026-10-06.2100-12-31": 0.0405}}
    rows.append(("reform", out(many, 2026, r)))
    r = {
        "gov.dwp.support_for_mortgage_interest.capital_limit.lower": {"2020-01-01.2100-12-31": 0},
        "gov.dwp.support_for_mortgage_interest.standard_interest_rate": {"2020-01-01.2100-12-31": -0.01},
    }
    rows.append(("odd reform", out(many, 2026, r)))
    raise AssertionError("\n" + "\n".join(map(str, rows)))
