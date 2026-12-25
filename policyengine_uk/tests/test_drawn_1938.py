import hashlib

import numpy as np
import pytest

import policyengine_uk
from policyengine_uk import Simulation

OLDER = "gov.hmrc.income_tax.allowances.personal_allowance.born_before_6_april_1938"
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
PERSON = [
    "personal_allowance",
    "adjusted_net_income",
    "income_tax",
    "marriage_allowance",
    "pension_credit_self_employment_deductions",
    "council_tax_reduction_scotland_self_employment_deductions",
    "national_insurance",
]
FAMILY = [
    "housing_benefit_applicable_income",
    "housing_benefit",
    "pension_credit",
    "pension_credit_income",
    "income_support",
]
HOME = ["household_net_income", "council_tax_reduction"]
try:
    from policyengine_uk.utils.income_tax import extra_allowance_born_before_1938

    FIX = True
except ImportError:
    FIX = False


def draw(rng, year, n, plain=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    limits = [0, 5_000, 10_599, 10_600, 10_630, 10_660, 10_661, 27_699, 27_700]
    limits += [27_760, 27_818, 27_820, 27_821, 42_385, 100_000, 121_200]
    for h in range(n):
        members = []
        for f in range(rng.choice([1, 1, 1, 2])):
            k = int(rng.choice([1, 2]))
            names = [f"p{h}_{f}_{i}" for i in range(k)]
            for name in names:
                p = {}
                p["age"] = int(rng.choice([rng.integers(20, 100), 76, 77, 78, 81]))
                if rng.random() < 0.3:
                    p["months_since_last_birthday"] = float(rng.integers(0, 12))
                kind = rng.integers(0, 6)
                money = lambda top: float(  # noqa: E731
                    rng.choice(limits) if rng.random() < 0.4 else rng.integers(0, top)
                )
                if kind in (0, 1, 4):
                    p["private_pension_income"] = money(30_000)
                if kind in (2, 3, 4):
                    p["self_employment_income"] = money(20_000)
                if kind == 5:
                    p["employment_income"] = money(30_000)
                if not plain and rng.random() < 0.35:
                    extra = rng.choice(
                        [
                            "savings_interest_income",
                            "dividend_income",
                            "property_income",
                            "gift_aid",
                            "personal_pension_contributions",
                            "blind_persons_allowance",
                            "married_couples_allowance",
                            "self_employment_income",
                            "state_pension_reported",
                        ]
                    )
                    p[str(extra)] = {
                        "blind_persons_allowance": 2_290.0,
                        "married_couples_allowance": 8_355.0,
                        "self_employment_income": -float(rng.integers(0, 5_000)),
                        "gift_aid": float(rng.integers(0, 2_000)),
                        "personal_pension_contributions": float(rng.integers(0, 3_600)),
                        "state_pension_reported": 6_029.0,
                    }.get(str(extra), money(15_000))
                p["would_claim_marriage_allowance"] = bool(rng.random() < 0.5)
                s["people"][name] = {v: {year: x} for v, x in p.items()}
            s["benunits"][f"b{h}_{f}"] = {
                "members": names,
                "is_married": {year: k == 2},
                "would_claim_pc": {year: True},
                "would_claim_housing_benefit": {year: True},
                "would_claim_council_tax_reduction": {year: True},
            }
            members += names
        s["households"][f"h{h}"] = {
            "members": members,
            "country": {year: NATIONS[h % 4]},
            "rent": {year: float(rng.choice([0, 5_200, 9_000]))},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "council_tax": {year: float(rng.choice([0, 1_300]))},
        }
    return s


def results(situation, year, off=False):
    reform = {f"{OLDER}.amount": {str(year): 0}} if off else None
    sim = Simulation(situation=situation, reform=reform)
    out = {v: np.asarray(sim.calculate(v, year)) for v in PERSON + FAMILY + HOME}
    out["bu"] = np.asarray(sim.populations["person"].entity and 0)
    return out


def digest(out):
    h = hashlib.sha256()
    for v in PERSON + FAMILY + HOME:
        h.update(np.asarray(out[v], dtype=np.float64).tobytes())
    return h.hexdigest()[:12]


def test_digests():
    """The fix with a nil amount is main, and the other years are main."""
    lines = []
    for year in (2015, 2016, 2017, 2019, 2021, 2023, 2026):
        s = draw(np.random.default_rng(year), year, 1500 if year == 2015 else 300)
        out = results(s, year, off=FIX and year == 2015)
        lines.append(f"{year} {digest(out)} {float(out['income_tax'].sum()):.2f}")
        if FIX and year > 2015:
            lines[-1] += f" {digest(results(s, year))}"
    pytest.fail("DIGEST " + str(FIX) + " " + " | ".join(lines), pytrace=False)


def show(s, h, new, old, index):
    text = [f"h{h} {s['households'][f'h{h}']['country']}"]
    for name in s["households"][f"h{h}"]["members"]:
        i = index["people"][name]
        p = {k: list(v.values())[0] for k, v in s["people"][name].items()}
        p.pop("would_claim_marriage_allowance")
        text.append(
            f"   {p} PA {old['personal_allowance'][i]:g}->{new['personal_allowance'][i]:g}"
            f" tax {old['income_tax'][i]:.2f}->{new['income_tax'][i]:.2f}"
            f" MA {old['marriage_allowance'][i]:g}->{new['marriage_allowance'][i]:g}"
        )
    for name, b in s["benunits"].items():
        if name.startswith(f"b{h}_"):
            j = index["benunits"][name]
            text.append(
                "   "
                + " ".join(
                    f"{v[:26]} {old[v][j]:.2f}->{new[v][j]:.2f}"
                    for v in FAMILY
                    if abs(old[v][j] - new[v][j]) > 0.004
                )
            )
    text.append(
        "   "
        + " ".join(
            f"{v} {old[v][h]:.2f}->{new[v][h]:.2f}"
            for v in HOME
            if abs(old[v][h] - new[v][h]) > 0.004
        )
    )
    return "\n".join(text)


@pytest.mark.skipif(not FIX, reason="the fix only")
@pytest.mark.parametrize("plain", [False])
def test_compare(plain):
    year = 2015
    s = draw(np.random.default_rng(1225), year, 9000, plain)
    new, old = results(s, year), results(s, year, off=True)
    index = {k: {n: i for i, n in enumerate(s[k])} for k in s}
    log = [f"plain={plain}"]
    # The law, by hand.
    ages = np.array([list(p["age"].values())[0] for p in s["people"].values()])
    months = np.array(
        [
            list(p.get("months_since_last_birthday", {0: 6.0}).values())[0]
            for p in s["people"].values()
        ]
    )
    # Born whole months before 6 October 2015; 77 y 6 m is 6 April 1938.
    old_enough = ages * 12 + months > 77 * 12 + 6
    ani = new["adjusted_net_income"].astype(float)
    ordinary = np.maximum(0, np.ceil(10_600 - np.maximum(0, ani - 100_000) / 2))
    law = np.where(
        old_enough,
        np.maximum(ordinary, 10_660 - np.maximum(0, ani - 27_700) / 2),
        ordinary,
    )
    cut = np.where(new["personal_allowance"] < law - 500, 1_060, 0)
    wrong = np.abs(new["personal_allowance"] - (law - cut)) > 0.01
    log.append(f"people {len(ages)} born before {old_enough.sum()} PA wrong {wrong.sum()}")
    log.append(f"PA cut by election {(cut > 0).sum()}")
    log.append(f"ANI changed {(new['adjusted_net_income'] != old['adjusted_net_income']).sum()}")
    d = {v: new[v].astype(float) - old[v].astype(float) for v in PERSON + FAMILY + HOME}
    for v in d:
        up, down = d[v] > 0.004, d[v] < -0.004
        log.append(
            f"{v}: up {up.sum()} max {d[v].max():.3f}; down {down.sum()} min {d[v].min():.3f}"
        )
    owner = {}
    for h in s["households"]:
        for m in s["households"][h]["members"]:
            owner[index["people"][m]] = int(h[1:])
    bowner = {index["benunits"][b]: int(b[1:].split("_")[0]) for b in s["benunits"]}
    touched = {owner[i] for i in np.flatnonzero(old_enough)}
    changed = {
        owner[i] for v in PERSON for i in np.flatnonzero(np.abs(d[v]) > 0.004)
    } | {h for v in HOME for h in np.flatnonzero(np.abs(d[v]) > 0.004).tolist()} | {bowner[j] for v in FAMILY for j in np.flatnonzero(np.abs(d[v]) > 0.004)}
    log.append(f"homes changed {len(changed)} with nobody born before {len(changed - touched)}")

    def examples(title, homes, n=4):
        homes = list(dict.fromkeys(homes))
        log.append(f"== {title}: {len(homes)}")
        log.extend(show(s, h, new, old, index) for h in homes[:n])

    head = log[:]
    log.clear()
    fam_tax = np.zeros(len(s["benunits"]))
    borne = {}
    for b, v in s["benunits"].items():
        for m in v["members"]:
            borne[index["people"][m]] = index["benunits"][b]
    np.add.at(fam_tax, [borne[i] for i in range(len(ages))], d["income_tax"])
    head.append(f"family tax: max {fam_tax.max():.3f} min {fam_tax.min():.3f}")
    couple = np.array([len(b["members"]) == 2 for b in s["benunits"].values()])
    head.append(f"single min {fam_tax[~couple].min():.3f}")
    gave = np.flatnonzero(d["income_tax"] > 0.004)
    head.append(f"tax up {len(gave)}, of them with partner's MA up {sum(1 for i in gave if d['marriage_allowance'][[k for k in borne if borne[k] == borne[i] and k != i]].max() > 0)}")
    rich = np.abs(d["housing_benefit_applicable_income"]) > 0.01
    same = np.array([np.abs(fam_tax[j]) < 0.004 for j in range(len(fam_tax))])
    head.append(f"HB income moves with no tax change {(rich & same).sum()}")
    lose = np.flatnonzero(d["household_net_income"] < -0.01)
    head.append(f"homes lose {len(lose)} worst {d['household_net_income'].min():.3f}")
    ctr = d["council_tax_reduction"]
    head.append(f"CTR min {ctr.min():.3f} max {ctr.max():.3f}")
    alone = np.array([not couple[borne[i]] for i in range(len(ages))])
    examples("single tax down over 12", [owner[i] for i in np.argsort(d["income_tax"]) if alone[i] and d["income_tax"][i] < -12.01], 5)
    examples("family tax", [bowner[j] for j in np.argsort(fam_tax)], 3)
    examples("HB income down", [bowner[j] for j in np.argsort(d["housing_benefit_applicable_income"])], 4)
    examples("PC award down", [bowner[j] for j in np.argsort(d["pension_credit"])], 3)
    examples("CTR down", np.argsort(ctr).tolist(), 3)
    by_hb = [bowner[j] for j in np.argsort(d["housing_benefit"]) if d["housing_benefit"][j] < -15.61]
    examples("HB award down over 15.60", by_hb, 3)
    pytest.fail("\n".join(log + head), pytrace=False)


def couples(rng, year, n):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(n):
        source = ["private_pension_income", "self_employment_income", "employment_income"]
        giver = {
            "age": int(rng.choice([70, 78, 81])),
            str(rng.choice(source)): float(rng.integers(10_400, 10_760)),
        }
        taker = {
            "age": int(rng.choice([70, 78, 81])),
            str(rng.choice(source)): float(rng.integers(0, 29_000)),
        }
        if rng.random() < 0.4:
            taker[str(rng.choice(["savings_interest_income", "property_income", "dividend_income"]))] = float(rng.integers(0, 12_000))
        names = [f"p{h}_0_0", f"p{h}_0_1"]
        for name, p in zip(names, (giver, taker)):
            s["people"][name] = {v: {year: x} for v, x in p.items()} | {"would_claim_marriage_allowance": {year: True}}
        s["benunits"][f"b{h}_0"] = {"members": names, "is_married": {year: True}, "would_claim_pc": {year: True}, "would_claim_housing_benefit": {year: True}}
        s["households"][f"h{h}"] = {"members": names, "country": {year: NATIONS[h % 4]}, "rent": {year: float(rng.integers(5_000, 30_000))}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "council_tax": {year: 1_300.0}}
    return s


@pytest.mark.skipif(not FIX, reason="the fix only")
def test_couples():
    year = 2015
    s = couples(np.random.default_rng(5), year, 6000)
    new, old = results(s, year), results(s, year, off=True)
    index = {k: {n: i for i, n in enumerate(s[k])} for k in s}
    d = {v: new[v].astype(float) - old[v].astype(float) for v in PERSON + FAMILY + HOME}
    log = []

    def worst(v, sign, n=3):
        for h in np.argsort(sign * d[v])[:n].tolist():
            log.append(f"[{v} {d[v][h]:.2f}] " + show(s, h, new, old, index))

    worst("housing_benefit_applicable_income", -1, 4)
    worst("housing_benefit_applicable_income", 1, 3)
    worst("housing_benefit", 1, 4)
    worst("housing_benefit", -1, 2)
    worst("household_net_income", 1, 3)
    worst("pension_credit", 1, 1)
    for v in d:
        log.append(f"{v}: up {(d[v] > 0.004).sum()} max {d[v].max():.3f}; down {(d[v] < -0.004).sum()} min {d[v].min():.3f}")
    n = d["household_net_income"]
    log.append(f"homes that lose {(n < -0.01).sum()}; newly elect {(d['marriage_allowance'] > 1).sum()}; stop {(d['marriage_allowance'] < -1).sum()}")
    pytest.fail("\n".join(log), pytrace=False)


@pytest.mark.skipif(not FIX, reason="the fix only")
def test_single_cases():
    year = 2015
    people = [
        # Tax already nil through another relief, with profit.
        {"age": 81, "self_employment_income": 12_000, "married_couples_allowance": 8_355},
        {"age": 81, "self_employment_income": 12_000, "blind_persons_allowance": 2_290},
        {"age": 81, "self_employment_income": 12_000, "personal_pension_contributions": 1_500},
        # The new issue.
        {"age": 70, "self_employment_income": 14_000, "blind_persons_allowance": 2_290},
        {"age": 81, "self_employment_income": 12_000},
        {"age": 81, "private_pension_income": 28_500, "property_income": 0},
        {"age": 81, "private_pension_income": 12_000, "property_income": 17_000},
    ]
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, p in enumerate(people):
        s["people"][f"p{i}"] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {"members": [f"p{i}"], "would_claim_housing_benefit": {year: True}}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "country": {year: "ENGLAND"}, "rent": {year: 9_000}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}
    new, old = results(s, year), results(s, year, off=True)
    names = ["income_tax", "pension_credit_self_employment_deductions", "housing_benefit_applicable_income", "housing_benefit"]
    pytest.fail("\n".join(f"{v}: main {np.round(old[v].astype(float), 2).tolist()} fix {np.round(new[v].astype(float), 2).tolist()}" for v in names), pytrace=False)
