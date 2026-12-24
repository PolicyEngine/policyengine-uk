"""Throwaway: prints figures and draws families."""
import numpy as np
from policyengine_uk import Simulation

AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
OUT = [
    "council_tax_reduction_working_age_adult_premiums",
    "council_tax_reduction_working_age_earnings_disregard",
    "simulated_council_tax_reduction_benunit",
    "council_tax_reduction_applicant_has_limited_capability_for_work",
]


def build(homes, year=2026):
    ps, bs, hs = {}, {}, {}
    for i, (country, units, extra) in enumerate(homes):
        allm = []
        for j, (people, bx) in enumerate(units):
            ms = []
            for k, p in enumerate(people):
                n = f"p{i}_{j}_{k}"
                ps[n] = {a: {year: v} for a, v in p.items()}
                ms.append(n)
            bs[f"b{i}_{j}"] = dict(
                members=ms,
                **{
                    a: {year: v}
                    for a, v in {
                        "would_claim_uc": False,
                        "would_claim_council_tax_reduction": True,
                        **bx,
                    }.items()
                },
            )
            allm += ms
        hs[f"h{i}"] = dict(
            members=allm,
            **{
                a: {year: v}
                for a, v in {
                    "country": country,
                    "region": country,
                    "local_authority": {
                        "SCOTLAND": "GLASGOW_CITY",
                        "WALES": "CARDIFF",
                    }[country],
                    "tenure_type": "OWNED_OUTRIGHT",
                    "council_tax": 2_000,
                    "savings": 0,
                    **extra,
                }.items()
            },
        )
    return dict(people=ps, benunits=bs, households=hs)


def run(homes, year=2026, reform=None):
    s = Simulation(situation=build(homes, year), reform=reform)
    r = {v: np.asarray(s.calculate(v, year), dtype=float) for v in OUT}
    r["ctr"] = np.asarray(s.calculate("council_tax_reduction", year), dtype=float)
    r["liable"] = np.asarray(
        s.calculate("council_tax_reduction_liable_person", year), dtype=float
    )
    return r


def test_look():
    lines = []

    def show(label, homes, year=2026, reform=None):
        r = run(homes, year, reform)
        lines.append(
            label + " | " + " ".join(f"{k[-14:]}={np.round(v, 2).tolist()}" for k, v in r.items())
        )

    name = {"is_council_tax_reduction_applicant": True}
    w17 = dict(age=17, is_hbai_adult=True, employment_income=12_000, weekly_hours=15)
    p21 = dict(age=21, is_hbai_adult=True, is_household_head=True, esa_contrib=6_000)
    for c in ("SCOTLAND", "WALES"):
        for b in (AA, PIP):
            show(f"P1 {c} {b[14:20]} unnamed", [(c, [([w17, {**p21, b: True}], {})], {})])
            show(f"P1 {c} {b[14:20]} head named", [(c, [([w17, {**p21, b: True, **name}], {})], {})])
            show(f"P1 {c} {b[14:20]} 17 is patient", [(c, [([{**w17, b: True}, p21], {})], {})])
            show(f"P1 {c} {b[14:20]} age 18", [(c, [([{**w17, "age": 18}, {**p21, b: True}], {})], {})])
    w = dict(age=60, employment_income=12_000, weekly_hours=15)
    pt = dict(age=58, private_pension_income=6_000)
    e = {"has_own_esa_award": True}
    P = {PIP: True}
    A = {AA: True}
    for c in ("SCOTLAND", "WALES"):
        for lab, a, b in [
            ("unnamed", {}, {}), ("patient", {}, name), ("worker", name, {}), ("both named", name, name),
        ]:
            show(f"P2 {c} PIP+esa {lab}", [(c, [([{**w, **a}, {**pt, **P, **e, **b}], {})], {})])
            show(f"P2 {c} PIP {lab}", [(c, [([{**w, **a}, {**pt, **P, **b}], {})], {})])
    show("both PIP, one esa, Wales", [("WALES", [([{**w, **P}, {**pt, **P, **e}], {})], {})])
    show("PIP esa + partner DLA, Wales", [("WALES", [([{**w, **A}, {**pt, **P, **e}], {})], {})])
    lp = dict(age=60, employment_income=11_000, weekly_hours=10)
    kid = dict(age=8)
    for x in ({}, P):
        show(f"P3 Wales lone parent {bool(x)}", [("WALES", [([{**lp, **x}, kid], {})], {})])
        show(f"P3 Scotland lone parent {bool(x)}", [("SCOTLAND", [([{**lp, **x}, kid], {})], {})])
    one = dict(age=60, private_pension_income=9_000)
    for x in ({}, P):
        show(f"body single {bool(x)}", [("SCOTLAND", [([{**one, **x}], {})], {})])
        show(f"17 alone {bool(x)}", [("SCOTLAND", [([{"age": 17, "is_hbai_adult": True, "private_pension_income": 9000, **x}], {})], {})])
        show(f"couple 17+17 {bool(x)}", [("SCOTLAND", [([{**w17, **x}, w17], {})], {})])
        show(f"second unit patient {bool(x)}", [("SCOTLAND", [([one], {}), ([{"age": 30, **x}], {})], {})])
        show(f"first patient, second unit {bool(x)}", [("SCOTLAND", [([{**one, **x}], {}), ([{"age": 30}], {})], {})])
    # partial entry
    esa_home = ("SCOTLAND", [([{**one, **P, **e}], {})], {})
    lcw = ("SCOTLAND", [([{**one, **P}], {"council_tax_reduction_applicant_has_limited_capability_for_work": True})], {})
    show("esa home alone", [esa_home])
    show("esa home beside entered lcw", [esa_home, lcw])
    liab = ("SCOTLAND", [([{**one, **P, "council_tax_reduction_liable_person": True}], {})], {})
    show("body home beside entered liability", [("SCOTLAND", [([{**one, **P}], {})], {}), liab])
    reform = {
        "gov.local_authorities.scotland.council_tax_reduction.working_age.adult_premiums.disability_premium.single": {"2026-01-01.2030-12-31": 100}
    }
    show("reform 100 a week", [("SCOTLAND", [([{**one, **P}], {})], {})], reform=reform)
    for y in (2015, 2018, 2021, 2022, 2023, 2024, 2025, 2027, 2030):
        for c in ("SCOTLAND", "WALES"):
            show(f"{y} {c} single", [(c, [([{**one, **P}], {})], {}), (c, [([{**w, **name}, {**pt, **P}], {})], {})], year=y)
    raise AssertionError("\n" + "\n".join(lines))


def drawn(seed, n=400):
    rng = np.random.default_rng(seed)
    homes, bare = [], []
    for _ in range(n):
        couple, kids = rng.random() < 0.6, int(rng.integers(0, 3))
        base = int(rng.integers(18, 71))
        adults = [
            dict(
                age=base if k == 0 else int(np.clip(base + rng.integers(-10, 11), 18, 70)),
                employment_income=float(rng.choice([0, 0.01, 1_040, 3_000, 8_000, 12_000])),
                self_employment_income=float(rng.choice([0, 0, 1_430, -2_000])),
                weekly_hours=int(rng.choice([0, 15, 16, 24, 30])),
                private_pension_income=float(rng.choice([0, 0, 6_000, 15_000])),
                receives_carers_allowance=bool(rng.random() < 0.2),
                is_disabled_for_benefits=bool(rng.random() < 0.1),
                has_own_esa_award=bool(rng.random() < 0.2),
                is_council_tax_reduction_applicant=bool(rng.random() < 0.3),
            )
            for k in range(2 if couple else 1)
        ]
        children = [dict(age=int(rng.integers(0, 12)), childcare_expenses=float(rng.choice([0, 2_600]))) for _ in range(kids)]
        flags = [{str(rng.choice([AA, PIP])): bool(rng.random() < 0.6)} for _ in adults]
        c = str(rng.choice(["SCOTLAND", "WALES"]))
        bx = {"would_claim_uc": bool(rng.random() < 0.3)}
        homes.append((c, [([{**a, **f} for a, f in zip(adults, flags)] + children, bx)], {}))
        bare.append((c, [(adults + children, bx)], {}))
    return homes, bare


def test_never_falls():
    for year in (2016, 2021, 2022, 2026):
        homes, bare = drawn(year)
        a, b = run(homes, year), run(bare, year)
        assert (a["ctr"] >= b["ctr"] - 0.01).all(), (year, np.where(a["ctr"] < b["ctr"] - 0.01), a["ctr"].min())
        assert (a["ctr"] > b["ctr"] + 0.01).any()


def test_same_alone_and_together():
    homes, _ = drawn(99, 40)
    together = run(homes)
    for i, h in enumerate(homes):
        alone = run([h])
        for k in ("ctr", OUT[0], OUT[1]):
            assert abs(alone[k][0] - together[k][i]) < 0.01, (i, k)
