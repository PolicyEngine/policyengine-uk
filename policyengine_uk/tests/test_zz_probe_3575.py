"""Throwaway probe."""
import hashlib
import math

import numpy as np
import pytest

from policyengine_uk import Simulation

RATES = {
    2015: (73.10, 57.90, 36.20, 29.05),
    2016: (73.10, 57.90, 36.20, 29.05),
    2017: (73.10, 57.90, 36.20, 0),
    2019: (73.10, 57.90, 38.55, 0),
    2021: (74.70, 59.20, 39.40, 0),
    2023: (84.80, 67.20, 44.70, 0),
    2025: (92.05, 72.90, 48.50, 0),
    2026: (95.55, 75.65, 50.35, 0),
}
NATIONS = ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
WEEKS = (0, 1, 12, 25, 26, 27, 39, 52)
FLAGS = (
    "has_own_esa_award",
    "esa_includes_support_component",
    "uc_limited_capability_for_WRA",
    "uc_limited_capability_for_work",
)


def draw(year, n, seed, two=False):
    rng = np.random.default_rng(seed + year)
    homes = []
    for h in range(n):
        age = int(rng.choice([18, 22, 24, 25, 30, 45, 58, 63]))
        s = int(rng.choice(WEEKS))
        w = int(rng.choice([0, 0, 1, 12, 25, 26, 39, 52]))
        a = int(rng.choice([0, 0, 13]))
        main, young, sup, wr = RATES[year]
        nil_r = 85 + 2 * main
        nil_s = 85 + 2 * (main + sup)
        pension = float(
            rng.choice([0, 0, 0, 85, 86, 150, nil_r - 0.1, nil_r, nil_s - 0.1, nil_s, 400])
        )
        pension = round(pension, 2)
        disabled = bool(rng.random() < 0.3)
        first = {"age": age, "private_pension_income": 52 * pension,
                 "is_disabled_for_benefits": disabled,
                 "employment_income": float(rng.choice([0, 0, 0, 5000]))}
        if disabled and rng.random() < 0.7:
            first["pip_dl_category"] = "STANDARD"
        families = [[first]]
        if rng.random() < 0.5:
            families[0].append({"age": int(rng.choice([20, 35, 50])),
                "employment_income": float(rng.choice([0, 0, 9000, 30000]))})
        for _ in range(int(rng.choice([0, 0, 1, 2, 3]))):
            families[0].append({"age": int(rng.choice([1, 3, 9, 14]))})
        if rng.random() < 0.2:
            families.append([{"age": 30, "employment_income": 15000.0}])
        legacy = bool(rng.random() < 0.3 and year < 2026)
        homes.append(dict(nation=str(rng.choice(NATIONS)), families=families,
            facts=(s, w, a, pension), legacy=legacy,
            rent=float(rng.choice([0, 6000, 12000])),
            council_tax=float(rng.choice([0, 1500]))))
    return homes


def capped(facts):
    s, w, a, _ = facts
    s = min(s, 52)
    w = min(w, 52 - s)
    return s, w, min(a, 52 - s - w)


def oracle(year, home):
    s, w, a = capped(home["facts"])
    main, young, sup, wr = RATES[year]
    pence = round(home["facts"][3] * 100)
    cut = max(pence - 8500, 0) // 2 / 100
    age = home["families"][0][0]["age"]
    return (s * max(main + sup - cut, 0) + w * max(main + wr - cut, 0)
            + a * max((young if age < 25 else main) - cut, 0))


def build(year, homes, how):
    sit = {"people": {}, "benunits": {}, "households": {}}
    firsts = []
    count = 0
    for h, home in enumerate(homes):
        members = []
        for f, family in enumerate(home["families"]):
            names = []
            for i, person in enumerate(family):
                name = f"p{h}_{f}_{i}"
                facts = dict(person)
                if f == 0 and i == 0:
                    firsts.append(count)
                    if home["legacy"]:
                        facts["housing_benefit_reported"] = 1
                    if how == "assessed":
                        s, w, a, pension = home["facts"]
                        facts.update(esa_contrib_use_assessed_award=True,
                            esa_contrib_assessed_conditions_met=True,
                            esa_contrib_assessed_support_group_weeks=s,
                            esa_contrib_assessed_work_related_group_weeks=w,
                            esa_contrib_assessed_assessment_phase_weeks=a,
                            esa_contrib_assessed_weekly_pension=pension)
                    elif how == "reported":
                        facts["esa_contrib_reported"] = oracle(year, home)
                sit["people"][name] = {k: {year: v} for k, v in facts.items()}
                names.append(name)
                count += 1
            sit["benunits"][f"b{h}_{f}"] = {"members": names,
                "would_claim_uc": {year: not (home["legacy"] and f == 0)}}
            members += names
        sit["households"][f"h{h}"] = {"members": members,
            "country": {year: home["nation"]}, "rent": {year: home["rent"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: home["council_tax"]}}
    return Simulation(situation=sit), np.array(firsts)


def net(sim, year):
    return np.asarray(sim.calculate("household_net_income", year), float)


def state(year, homes, flags):
    """The first person's four answers, entered; the award as reported."""
    base, firsts = build(year, homes, "reported")
    values = {v: np.asarray(base.calculate(v, year)).copy() for v in FLAGS}
    sim, _ = build(year, homes, "reported")
    disabled = np.array([h["families"][0][0]["is_disabled_for_benefits"] for h in homes])
    for v, answer in zip(FLAGS, flags):
        values[v][firsts] = disabled if answer is None else answer
        sim.set_input(v, year, values[v])
    return net(sim, year)


@pytest.mark.parametrize("year", list(RATES))
def test_law(year):
    homes = draw(year, 160, 11)
    assessed, firsts = build(year, homes, "assessed")
    reported, _ = build(year, homes, "reported")
    n1, nm = net(assessed, year), net(reported, year)
    amounts = np.asarray(assessed.calculate("esa_contrib", year), float)[firsts]
    wrong_amount = np.abs(amounts - [oracle(year, h) for h in homes]) > 0.02
    support = state(year, homes, (True, True, True, True))
    work = state(year, homes, (True, False, False, True))
    phase = state(year, homes, (True, False, False, False))
    nothing = state(year, homes, (False, False, None, None))
    weeks = np.array([capped(h["facts"]) for h in homes], float)
    rest = 52 - weeks.sum(1)
    truth = (weeks[:, 0] * support + weeks[:, 1] * work + weeks[:, 2] * phase
             + rest * nothing) / 52
    e1, em = np.abs(n1 - truth), np.abs(nm - truth)
    got = {v: np.asarray(assessed.calculate(v, year))[firsts] for v in FLAGS}
    lines = [f"{year}: wrong award {wrong_amount.sum()}; mean error repair {e1.mean():.0f} main {em.mean():.0f}; "
             f"nearer {(e1 < em - 1).sum()} further {(e1 > em + 1).sum()}"]
    for i in np.argsort(em - e1)[:7]:
        if e1[i] > em[i] + 1:
            h = homes[i]
            p = h["families"][0][0]
            lines.append(f"{h['nation'][:3]} {h['facts']} leg{int(h['legacy'])} age{p['age']} dis{int(p['is_disabled_for_benefits'])} pip{int('pip_dl_category' in p)} fam{[len(f) for f in h['families']]} "
                f"net {n1[i]:.0f} main {nm[i]:.0f} truth {truth[i]:.0f} S{support[i]:.0f} W{work[i]:.0f} A{phase[i]:.0f} N{nothing[i]:.0f} " + "".join(str(int(got[v][i])) for v in FLAGS))
    pytest.fail("\n".join(lines), pytrace=False)


def test_unused(year=2025):
    lines = []
    for year in RATES:
        homes = draw(year, 120, 5)
        for how in ("none", "reported"):
            sim, _ = build(year, homes, how)
            text = ""
            for v in ("household_net_income", "universal_credit", "housing_benefit", "council_tax_reduction",
                      "income_tax", "tax_free_childcare", "extended_childcare_entitlement", *FLAGS):
                text += np.round(np.asarray(sim.calculate(v, year), float), 1).tobytes().hex()
            lines.append(f"{year} {how} {hashlib.sha256(text.encode()).hexdigest()[:12]} {net(sim, year).sum():.0f}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_branches():
    out = []
    for year, s, w in ((2025, 52, 0), (2015, 0, 39), (2026, 52, 0), (2023, 0, 52)):
        def make(extra):
            sit = {"people": {"a": {"age": {year: 40}, **{k: {year: v} for k, v in extra.items()}, "employment_income": {year: 6000}}},
                "benunits": {"b": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "country": {year: "ENGLAND"}, "rent": {year: 6000}}}}
            return sit
        facts = make(dict(esa_contrib_use_assessed_award=True, esa_contrib_assessed_conditions_met=True,
            esa_contrib_assessed_support_group_weeks=s, esa_contrib_assessed_work_related_group_weeks=w))
        plain = make(dict(esa_contrib_reported=oracle(year, dict(facts=(s, w, 0, 0), families=[[{"age": 40}]])),
            uc_limited_capability_for_WRA=s >= 26, uc_limited_capability_for_work=True, esa_includes_support_component=s > 0))
        A, P = Simulation(situation=facts), Simulation(situation=plain)
        el = lambda x: float((x.calculate("uc_LCWRA_element", year) + x.calculate("uc_LCW_element", year))[0])
        res = [el(A), el(P), float(A.calculate("marginal_tax_rate", year)[0]), float(P.calculate("marginal_tax_rate", year)[0])]
        fresh = Simulation(situation=facts)
        res += [el(fresh.clone()), el(fresh.get_branch("x")), el(A.clone())]
        ref = Simulation(situation=facts, reform={"gov.dwp.ESA.contrib.support_component": {str(year): 60}})
        res += [el(ref), float(ref.calculate("esa_contrib", year)[0]), float(ref.baseline.calculate("esa_contrib", year)[0]) if getattr(ref, "baseline", None) else -1]
        out.append(f"{year} " + " ".join(f"{r:.4f}" for r in res))
    # Axes, as the household API uses them.
    sit = make({})
    sit["people"]["a"].update(esa_contrib_use_assessed_award={2025: True}, esa_contrib_assessed_conditions_met={2025: True},
        esa_contrib_assessed_support_group_weeks={2025: 52}, age={2025: 40}, employment_income={2025: None})
    sit["households"]["h"] = {"members": ["a"], "country": {2025: "ENGLAND"}}
    sit["axes"] = [[{"name": "employment_income", "min": 0, "max": 20000, "count": 5, "period": 2025}]]
    ax = Simulation(situation=sit)
    out.append("axes " + str(ax.calculate("uc_LCWRA_element", 2025).tolist()) + str(ax.calculate("esa_contrib", 2025).tolist()))
    pytest.fail("\n".join(out), pytrace=False)


def test_income_support_and_year_2026():
    out = []
    # A lone carer with an old Income Support award and a nil allowance.
    for pension in (0, 269, 270):
        for support in (0, 52):
            sit = {"people": {"a": {"age": {2025: 40}, "income_support_reported": {2025: 100}, "is_carer_for_benefits": {2025: True},
                "private_pension_income": {2025: 52 * pension}, "esa_contrib_use_assessed_award": {2025: True},
                "esa_contrib_assessed_conditions_met": {2025: True}, "esa_contrib_assessed_support_group_weeks": {2025: support},
                "esa_contrib_assessed_work_related_group_weeks": {2025: 52 - support},
                "esa_contrib_assessed_weekly_pension": {2025: pension}, "pip_dl_category": {2025: "ENHANCED"}}},
                "benunits": {"b": {"members": ["a"], "would_claim_uc": {2025: False}}},
                "households": {"h": {"members": ["a"], "country": {2025: "ENGLAND"}}}}
            S = Simulation(situation=sit)
            out.append(f"{pension} {support} esa {S.calculate('esa_contrib', 2025)[0]:.2f} IS {S.calculate('income_support', 2025)[0]:.2f} elig {S.calculate('income_support_eligible', 2025)[0]} appl {S.calculate('income_support_applicable_income', 2025)[0]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)
