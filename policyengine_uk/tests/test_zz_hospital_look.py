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
                    "region": "LONDON" if country == "ENGLAND" else country,
                    "local_authority": {
                        "SCOTLAND": "GLASGOW_CITY",
                        "WALES": "CARDIFF",
                        "ENGLAND": "MERTON",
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



name = {"is_council_tax_reduction_applicant": True}
P, A, E = {PIP: True}, {AA: True}, {"has_own_esa_award": True}
one = dict(age=60, private_pension_income=9_000)
w = dict(age=60, employment_income=12_000, weekly_hours=15)
pt = dict(age=58, private_pension_income=6_000)
w17 = dict(age=17, is_hbai_adult=True, employment_income=12_000, weekly_hours=15)
SHARE = {"liable_for_share_of_household_rent": True}
RENT = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 7_200}
ST = {"in_HE": True, "is_in_full_time_education": True, "current_education": "TERTIARY"}


def test_print():
    lines = []

    def show(label, homes, year=2026, reform=None):
        r = run(homes, year, reform)
        lines.append(label + " | " + " ".join(f"{k[-14:]}={np.round(v, 2).tolist()}" for k, v in r.items()))

    for c in ("SCOTLAND", "WALES"):
        for lab, a, b in [("none", {}, {}), ("student+esa partner", {**ST}, E), ("student patient's partner esa", {**ST, **P}, E)]:
            for x in ({}, A):
                show(f"shared bill {c} {lab} {bool(x)}", [(c, [([{**pt, **b, **x}, {**w, **a}], SHARE), ([{"age": 30}], SHARE)], RENT)])
        for ag in (18, 64, 65, 66, 67):
            show(f"single {c} age {ag}", [(c, [([{**one, **P, "age": ag}], {})], {})])
        uc = {"would_claim_uc": True}
        out = {"uc_is_ineligible_partner": True}
        hh = {"is_household_head": True, "is_hbai_adult": True}
        y = dict(age=17, is_hbai_adult=True)
        show(f"UC {c} liable 21 has award, patient 17 outside", [(c, [([{**w, "age": 21, **hh}, {**y, **P, **out}], uc)], RENT)])
        show(f"UC {c} 17 has award, liable patient 21 outside", [(c, [([{**pt, "age": 21, **hh, **P, **out}, {**w17}], uc)], RENT)])
        show(f"loss {c}", [(c, [([{**one, **P, "self_employment_income": -3_000}], {})], {})])
        path = f"gov.local_authorities.{c.lower()}.council_tax_reduction.working_age."
        for k, v in [("adult_premiums.disability_premium.couple", 0), ("adult_premiums.disability_premium.couple", 80), ("earnings_disregard.disability_or_carer", 30)]:
            show(f"reform {c} {k[-24:]} {v}", [(c, [([w, {**pt, **P}], {})], {})], reform={path + k: {"2026-01-01.2030-12-31": v}})
        show(f"entered lcw false {c}", [(c, [([{**one, **P, **E}], {"council_tax_reduction_applicant_has_limited_capability_for_work": False})], {})])
        show(f"PIP false/AA other {c}", [(c, [([{**w, **A, PIP: False}, {**pt, AA: False, PIP: False}], {})], {})])
    # Both adults liable, and no Personal Independence Payment in Wales: the repair must change nothing.
    rng = np.random.default_rng(7)
    for year in (2015, 2019, 2022, 2026):
        homes = []
        for _ in range(250):
            c = str(rng.choice(["SCOTLAND", "WALES"]))
            base = int(rng.integers(20, 70))
            nm = int(rng.integers(0, 3))
            ad = []
            for k in range(2):
                f = {str(rng.choice([AA, PIP]) if c == "SCOTLAND" else AA): bool(rng.random() < 0.5)}
                ad.append(dict(age=int(np.clip(base + k * rng.integers(-8, 9), 18, 70)), employment_income=float(rng.choice([0, 6_000, 12_000])), weekly_hours=15,
                    private_pension_income=float(rng.choice([0, 6_000])), has_own_esa_award=bool(rng.random() < 0.3), is_council_tax_reduction_applicant=nm == k, **f))
            homes.append((c, [(ad, {"would_claim_uc": bool(rng.random() < 0.3)})], RENT))
        r = run(homes, year)
        assert r["liable"].all()
        lines.append(f"SAME {year} {r['ctr'].sum():.2f} {r[OUT[0]].sum():.2f} {(r[OUT[0]] > 0).sum()}")
    raise AssertionError("\n" + "\n".join(lines))


def test_england_unmoved():
    rng = np.random.default_rng(3)
    homes, bare = [], []
    for _ in range(120):
        ad = [dict(age=int(rng.integers(40, 72)), employment_income=float(rng.choice([0, 6_000, 12_000])), weekly_hours=15, private_pension_income=6_000.0) for _ in range(2)]
        ad[1]["age"] = int(np.clip(ad[0]["age"] + 3, 18, 72))
        fl = [{str(rng.choice([AA, PIP])): True}, {str(rng.choice([AA, PIP])): bool(rng.random() < 0.5)}]
        homes.append(("ENGLAND", [([{**a, **f} for a, f in zip(ad, fl)], {})], {}))
        bare.append(("ENGLAND", [(ad, {})], {}))
    a, b = run(homes), run(bare)
    working = np.array([h[1][0][0][0]["age"] < 62 for h in homes])
    assert working.any()
    np.testing.assert_allclose(a["ctr"][working], b["ctr"][working], atol=0.01)
