"""Throwaway check: awards against an oracle written apart from the model."""

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
POINTS = {
    "dl": {
        "preparing_food": [0, 2, 2, 2, 4, 8],
        "taking_nutrition": [0, 2, 2, 4, 6, 10],
        "managing_therapy": [0, 1, 2, 4, 6, 8],
        "washing_and_bathing": [0, 2, 2, 2, 3, 4, 8],
        "managing_toilet_needs": [0, 2, 2, 4, 6, 8],
        "dressing_and_undressing": [0, 2, 2, 2, 4, 8],
        "communicating_verbally": [0, 2, 4, 8, 12],
        "reading_and_understanding": [0, 2, 2, 4, 8],
        "engaging_with_people": [0, 2, 4, 8],
        "making_budgeting_decisions": [0, 2, 4, 6],
    },
    "m": {
        "planning_and_following_journeys": [0, 4, 8, 10, 10, 12],
        "moving_around": [0, 4, 8, 10, 12, 12],
    },
}
ADP = {"dl": "adp_daily_living", "m": "adp_mobility"}
YEARS = range(2023, 2030)


def simulation(people, regions, **kw):
    names = [f"p{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": dict(zip(names, people)),
            "benunits": {f"b{n}": {"members": [n]} for n in names},
            "households": {
                f"h{n}": {"members": [n], "region": {"2022": r}}
                for n, r in zip(names, regions)
            },
        },
        **kw,
    )


def draw(seed, density, n):
    rng = np.random.default_rng(seed)

    def pick(choices):
        return choices[int(rng.integers(len(choices)))]

    people = []
    for _ in range(n):
        p = {"age": {"2022": int(rng.integers(17, 80))}}
        for c in ("dl", "m"):
            for v, choices in {
                f"pip_{c}_category": ["NONE", "STANDARD", "ENHANCED"],
                f"{ADP[c]}_category": ["NONE", "STANDARD", "ENHANCED"],
                f"pip_{c}_points": [-1, 0, 7, 8, 11, 12, 40],
            }.items():
                if rng.random() < 0.5:
                    continue
                for y in range(2022, 2028):
                    if rng.random() < density:
                        p.setdefault(v, {})[str(y)] = pick(choices)
            if rng.random() < 0.6:
                for a, points in POINTS[c].items():
                    for y in range(2022, 2028):
                        if rng.random() < (0.05 if c == "dl" else 0.15):
                            p.setdefault(f"pip_{c}_{a}", {})[str(y)] = pick(
                                ["NOT_GIVEN", *"ABCDEFG"[: len(points)]]
                            )
        if rng.random() < 0.4:
            p["has_transferred_to_adp"] = {"2024": True}
        people.append(p)
    return people, [REGIONS[i % 4] for i in range(n)]


def described_in(p, c, y):
    return any(
        letter != "NOT_GIVEN"
        for a in POINTS[c]
        for year, letter in p.get(f"pip_{c}_{a}", {}).items()
        if int(year) == y
    )


def band(points):
    return "ENHANCED" if points >= 12 else "STANDARD" if points >= 8 else "NONE"


def oracle(people, i, c, y, uses_adp):
    """The category paid to person i, from the documented rules."""
    p = people[i]
    cat, adp, total = f"pip_{c}_category", f"{ADP[c]}_category", f"pip_{c}_points"
    if any(described_in(p, c, t) for t in range(2022, y + 1)):
        score = 0
        for a, points in POINTS[c].items():
            given = {
                int(t): letter
                for t, letter in p.get(f"pip_{c}_{a}", {}).items()
                if letter != "NOT_GIVEN" and int(t) <= y
            }
            if given:
                score += points["ABCDEFG".index(given[max(given)])]
        result = None
        for t in range(y, 2021, -1):  # the latest year with evidence
            k = str(t)
            if uses_adp and p.get(adp, {}).get(k, "NONE") != "NONE":
                result = p[adp][k]
            elif p.get(cat, {}).get(k, "NONE") != "NONE":
                result = p[cat][k]
            elif p.get(total, {}).get(k, -1) != -1:
                result = band(p[total][k])
            elif described_in(p, c, t):
                result = band(score)
            if result:
                return result, True

    # No descriptors: main's rules, where an input is stored for everyone.
    def stored_years(v):
        return sorted({int(t) for q in people for t in q.get(v, {}) if int(t) <= y})

    if uses_adp and stored_years(adp):
        return p.get(adp, {}).get(str(stored_years(adp)[-1]), "NONE"), False
    cats = stored_years(cat)
    if cats and cats[-1] == y:
        return p.get(cat, {}).get(str(y), "NONE"), False
    totals = {int(t): v for t, v in p.get(total, {}).items() if int(t) <= y and v != -1}
    if totals and (not cats or max(totals) > cats[-1]):
        return band(totals[max(totals)]), False
    return (p.get(cat, {}).get(str(cats[-1]), "NONE") if cats else "NONE"), False


def paid(sim, c, y):
    """Each person's category, read from the amount of PIP or ADP paid."""
    gov = sim.tax_benefit_system.parameters(f"{y}-04-06").gov
    pip_rates = gov.dwp.pip[{"dl": "daily_living", "m": "mobility"}[c]]
    adp_rates = gov.social_security_scotland.adult_disability_payment[
        {"dl": "daily_living", "m": "mobility"}[c]
    ]
    uses = np.asarray(sim.calculate("uses_adp", y))
    pip = np.asarray(sim.calculate(f"pip_{c}", y)) / 52
    adp = np.asarray(sim.calculate(ADP[c], y)) / 52
    out = []
    for u, a, b in zip(uses, pip, adp):
        assert (a if u else b) == 0
        amount, rates = (b, adp_rates) if u else (a, pip_rates)
        near = {
            "NONE": 0,
            "STANDARD": rates.standard,
            "ENHANCED": rates.enhanced,
        }
        best = min(near, key=lambda k: abs(near[k] - amount))
        out.append((best, abs(near[best] - amount)))
    return uses, out


def check(sim, people, years=YEARS):
    wrong, counts = [], {True: 0, False: 0}
    for y in years:
        enhanced = np.asarray(sim.calculate("receives_enhanced_pip_dl", y))
        for c in ("dl", "m"):
            uses, got = paid(sim, c, y)
            for i, (category, gap) in enumerate(got):
                want, described = oracle(people, i, c, y, uses[i])
                counts[described] += 1
                if category != want or gap > 0.05:
                    wrong.append(
                        (y, c, i, bool(uses[i]), described, category, want, gap)
                    )
                if c == "dl" and enhanced[i] != (want == "ENHANCED" and not uses[i]):
                    wrong.append((y, "receives_enhanced", i))
    assert not wrong, (len(wrong), wrong[:3], [people[w[2]] for w in wrong[:2]])
    return counts


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("density", [0.01, 0.1, 0.4])
def test_oracle(seed, density):
    people, regions = draw(100 + seed, density, 240)
    counts = check(simulation(people, regions), people)
    assert counts[True] > 500 and counts[False] > 500, counts


@pytest.mark.parametrize("part", range(16))
def test_same_alone(part):
    people, regions = draw(500 + part, [0.05, 0.3][part % 2], 200)
    together = simulation(people, regions)
    names = ["pip_dl", "pip_m", *ADP.values(), "receives_enhanced_pip_dl", "pip"]
    names += ["pip_dl_activity_points", "pip_m_activity_points"]
    all_ = {(v, y): np.asarray(together.calculate(v, y)) for v in names for y in YEARS}
    seen = 0
    for i in range(0, 16):
        alone = simulation([people[i]], [regions[i]])
        for y in YEARS:
            for c in ("dl", "m"):
                if all_[f"pip_{c}_activity_points", y][i] == -1:
                    continue
                seen += 1
                for v in (f"pip_{c}", ADP[c], f"pip_{c}_activity_points"):
                    assert all_[v, y][i] == np.asarray(alone.calculate(v, y))[0], (
                        v,
                        y,
                        people[i],
                    )
    assert seen > 20


def test_every_mix_of_dates():
    # Each source absent or for one of four years: 5 x 5 x 5 x 5 people, twice.
    when = [None, "2024", "2025", "2026", "2027"]
    people = []
    for a in when:
        for b in when:
            for d in when:
                for e in when:
                    p = {"age": {"2022": 40}}
                    for c, activity, letter in (
                        ("dl", "communicating_verbally", "E"),
                        ("m", "moving_around", "C"),
                    ):
                        if a:
                            p[f"pip_{c}_category"] = {a: "STANDARD"}
                        if b:
                            p[f"pip_{c}_points"] = {b: 0}
                        if d:
                            p[f"pip_{c}_{activity}"] = {d: letter}
                        if e:
                            p[f"{ADP[c]}_category"] = {e: "ENHANCED"}
                    people.append(p)
    for region in REGIONS:
        check(simulation(people, [region] * len(people)), people)


def test_strangers_descriptors_change_nothing_for_people_without():
    people, regions = draw(77, 0.1, 400)
    stripped = [
        {
            k: v
            for k, v in p.items()
            if not any(k == f"pip_{c}_{a}" for c in POINTS for a in POINTS[c])
        }
        for p in people
    ]
    with_, without = simulation(people, regions), simulation(stripped, regions)
    for y in YEARS:
        for c in ("dl", "m"):
            free = np.asarray(with_.calculate(f"pip_{c}_activity_points", y)) == -1
            assert 0 < free.sum() < 400
            for v in (f"pip_{c}", ADP[c], f"pip_{c}_category", f"{ADP[c]}_category"):
                a, b = (np.asarray(s.calculate(v, y)) for s in (with_, without))
                assert a[free].tolist() == b[free].tolist(), (v, y)


@pytest.mark.parametrize("region", REGIONS)
def test_the_reviewers_people(region):
    a = {
        "age": {"2022": 40},
        "pip_dl_communicating_verbally": {"2026": "E"},
        "pip_m_moving_around": {"2026": "E"},
    }
    for kind in ("pip", "adp"):
        n = ("pip_dl", "pip_m") if kind == "pip" else tuple(ADP.values())
        b = {"age": {"2022": 40}} | {f"{x}_category": {"2026": "STANDARD"} for x in n}
        sim = simulation([a, b], [region] * 2)
        out = (
            ("adp_daily_living", "adp_mobility")
            if region == "SCOTLAND"
            else (
                "pip_dl",
                "pip_m",
            )
        )
        got = [[float(sim.calculate(v, y)[0]) for v in out] for y in (2025, 2026, 2027)]
        assert got[0] == [0, 0]
        assert got[1] == pytest.approx([5959.20, 4160.00], abs=0.01)
        assert sum(got[2]) == pytest.approx(10473.36, abs=0.02)
        early = {k: ({"2025": "E"} if k != "age" else v) for k, v in a.items()}
        sim = simulation([early, b], [region] * 2)
        got = [float(sim.calculate(v, 2026)[0]) for v in out]
        assert got == pytest.approx([5959.20, 4160.00], abs=0.01)


def test_branches_clones_and_later_inputs():
    people, regions = draw(31, 0.1, 200)
    sim = simulation(people, regions)
    check(sim, people)
    check(sim.clone(), people)
    check(sim.get_branch("other", clone_system=True), people)
    check(simulation(people, regions).get_branch("other"), people)
    # A category set after building, before any calculation.
    fresh = simulation(people, regions).clone()
    values = ["ENHANCED" if i % 3 == 0 else "NONE" for i in range(200)]
    for c in ("dl", "m"):
        fresh.set_input(f"pip_{c}_category", 2026, np.array(values))
    changed = [
        p
        | {
            f"pip_{c}_category": p.get(f"pip_{c}_category", {}) | {"2026": v}
            for c in ("dl", "m")
        }
        for p, v in zip(people, values)
    ]
    check(fresh, changed)
