"""Prints a comparison and then fails on purpose. Not for merging."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.tests.weigh_3628_homes import *
from policyengine_uk.tests.weigh_3628_law import *
from policyengine_uk.utils.scenario import Scenario


def home(people, region="WALES", area="CARDIFF", rent=0, council_tax=1_400, tenure=None):
    return dict(region=region, area=area, people=people, couple=len(people) > 1,
                tenure=tenure or ("RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"),
                rent=rent, council_tax=council_tax, savings=0)


def trader(profit, age=40, hours=1_820, startup=False):
    return dict(age=age, hours=hours, trade=profit, startup=startup)


def test_homes():
    out = [""]
    carer = dict(age=40, hours=0, trade=0, pay=0, startup=False)
    worker = dict(age=40, hours=1_820, pay=18_000, trade=0, startup=False)
    cases = {
        "A scp": home([trader(2_000), worker, dict(age=5, months=0)], "SCOTLAND", "GLASGOW_CITY"),
        "A4 scp child 4": home([trader(2_000), worker, dict(age=4, months=0)], "SCOTLAND", "GLASGOW_CITY"),
        "D ctr": home([trader(13_000)], rent=8_000),
        "E foods": home([trader(1_000), carer, dict(age=2, months=0)], "SCOTLAND", "GLASGOW_CITY"),
        "B limit": home([trader(8_197.60)], rent=126.45),
        "S single": home([trader(2_000)]),
    }
    for name, h in cases.items():
        for year in (2020, 2021):
            v, law, months, f, checks = compare([h], year)
            out.append(f"{name} {year} award by month {months['5'][0].tolist()} actual {f['actual'][0]:.2f} floored {f['floored'][0]:.2f} max {f['maximum'][0]:.2f} cb {f['benefit'][0]:.2f}")
            out.append("  main/pr/law " + " | ".join(f"{k[:22]} {v['main'][k][0]:.2f} {v['pr'][k][0]:.6g} {law['5'][k][0]:.2f}" for k in v["main"] if max(abs(v["main"][k][0]), abs(v["pr"][k][0]), abs(law["5"][k][0])) > 0.0001))
            if year == 2021:
                out.append("  parts ctr " + " ".join(f"{p}={v[p]['council_tax_benefit'][0]:.2f}" for p in PARTS))
    raise AssertionError("\n".join(out))


def test_limits():
    out = [""]
    r = np.random.default_rng(5)
    base = []
    while len(base) < 1_500:
        profit = int(r.integers(806_000, 956_000))  # pence
        net = profit - 15_860
        if (63 * net) % 100:
            continue
        rent = 63 * net // 100 - 12 * 41_151
        if rent > 0:
            base.append((profit / 100, rent / 100))
    for label, startup, setting in (("floor", False, "pr"), ("floor", False, "main"), ("start-up", True, "main"), ("start-up", True, "pr")):
        homes = [home([trader(p, startup=startup)], rent=q) for p, q in base]
        # whole-year settings: the increase lasts all year, so the limit is one figure
        reform = {**SETTINGS[setting]}
        if startup:
            reform = {**reform, UPLIFT: 12}
        s = run(homes, 2021, reform)
        uc = by_home(s, "universal_credit", 2021)
        ctr = by_home(s, "council_tax_benefit", 2021)
        tiny = (uc > 0) & (uc < 0.06)
        out.append(f"exact limit {label} {setting}: awards above nil under 6p {tiny.sum()} of {len(homes)}, over 6p {(uc >= 0.06).sum()}, largest tiny {uc[tiny].max() if tiny.any() else 0:.6f}; reduction mean with {ctr[tiny].mean() if tiny.any() else 0:.2f} without {ctr[~tiny].mean():.2f}")
    raise AssertionError("\n".join(out))


def test_entered():
    out = [""]
    for label, extra in (("nothing else", {}), ("pay 9000", {"employment_income": 9_000}), ("trade 2000", {"self_employment_income": 2_000})):
        for year in (2019, 2020, 2021):
            row = []
            for setting in ("main", "pr"):
                person = {"age": {year: 40}, "hours_worked": {year: 1_820}, "uc_individual_earned_income": {year: 6_000}, **{k: {year: x} for k, x in extra.items()}}
                sit = {
                    "people": {"a": person},
                    "benunits": {"f": {"members": ["a"], "would_claim_uc": {year: True}, "would_claim_council_tax_reduction": {year: True}}},
                    "households": {"h": {"members": ["a"], "region": {year: "WALES"}, "local_authority": {year: "CARDIFF"}, "tenure_type": {year: "OWNED_OUTRIGHT"}, "council_tax": {year: 1_400}}},
                }
                scenario = Scenario(parameter_changes=dict(SETTINGS[setting])) if SETTINGS[setting] else None
                s = Simulation(situation=sit, scenario=scenario)
                row.append(" ".join(f"{float(np.asarray(s.calculate(k, year)).sum()):.2f}" for k in ("uc_mif_applies", "universal_credit", "council_tax_benefit")))
            out.append(f"entered 6000, {label}, {year}: main {row[0]} | pr {row[1]}")
    raise AssertionError("\n".join(out))


def test_wales():
    out = [""]
    homes = draw(36284, 400, ["WALES"], children="maybe") + draw(36285, 1200, ["WALES"], children="maybe")
    v, law, months, f, checks = compare(homes, 2021)
    on = months["5"] > 0.005
    bound = f["floored"] > f["actual"] + 0.01
    # WSI 2013/3029 Sch 6 paras 3 and 9 by hand, for months with an award
    worst = 0
    for part, (up, extra) in {"eased_uplift": (1, 0), "floor_uplift": (1, 0), "floor_63": (0, 0), "floor_55": (0, 0)}.items():
        award = v[part]["universal_credit"]
        e = f["actual"] if part.startswith("eased") else f["floored"]
        top = f["maximum"] - 6 * 86.67 + 12 * 86.67 * up
        tariff = np.array([4.35 * 12 * np.ceil(max(0, h["savings"] - 6_000) / 250) for h in homes])
        ct = np.array([h["council_tax"] for h in homes])
        hand = np.maximum(0, ct - 0.2 * np.maximum(0, e + tariff + award - top))
        d = np.abs(hand - v[part]["council_tax_benefit"])[(award > 0.1)]
        worst = max(worst, d.max())
        out.append(f"hand reduction against the model, {part}: {(d > 0.05).sum()} of {len(d)} differ, largest {d.max():.2f}")
    k = "council_tax_benefit"
    for label, only in (("all", np.ones(len(homes), bool)), ("first 400", np.arange(len(homes)) < 400), ("award all year, floor counts", on.all(axis=1) & bound), ("award some months, floor counts", on.any(axis=1) & ~on.all(axis=1) & bound)):
        out.append(f"Wales {label} n={only.sum()}: {tally(v, law, k, only)['text']}")
        gm, gp = np.abs(v["main"][k] - law["5"][k])[only], np.abs(v["pr"][k] - law["5"][k])[only]
        out.append(f"  total gap from the law main {gm.sum():.0f} pr {gp.sum():.0f}; over 10 pounds off main {(gm > 10).sum()} pr {(gp > 10).sum()}; at 5m nearer {(gp < gm - 0.01).sum()} further {(gp > gm + 0.01).sum()}")
        out.append(f"  net income {tally(v, law, 'household_net_income', only)['text']}")
    v2, law2, *_ = compare(homes, 2020)
    out.append(f"2020 reduction {tally(v2, law2, k)['text']}")
    out.append(f"2020 net {tally(v2, law2, 'household_net_income')['text']}")
    raise AssertionError("\n".join(out))


def test_scots_again():
    out = [""]
    ALL = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]
    for label, homes, own in (("scot400", draw(36281, 400, ["SCOTLAND"]), True), ("scot1500", draw(36283, 1500, ["SCOTLAND"]), True), ("care", draw(36296, 600, ALL, childcare=True), False)):
        v, law, months, f, checks = compare(homes, 2021, own)
        net = tally(v, law, "household_net_income")["gain"]
        for key in ("scottish_child_payment", "best_start_foods", "tax_free_childcare"):
            m = np.abs(v["pr"][key] - v["main"][key]) > 0.005
            if m.any():
                out.append(f"{label} {key} moves {m.sum()}: net gain {np.round(net[m], 2).tolist()} law {np.round(law['5'][key][m], 2).tolist()} pr {np.round(v['pr'][key][m], 2).tolist()}")
            if key == "tax_free_childcare":
                for i in np.flatnonzero(m):
                    out.append(f"TFC {homes[i]}")
                    out.append(str({k: [round(float(x), 2) for x in (v['main'][k][i], v['pr'][k][i], law['5'][k][i])] for k in ("universal_credit", key, "household_net_income")}))
        g = np.abs(v["pr"]["best_start_foods"] - law["5"]["best_start_foods"])
        out.append(f"{label} Best Start Foods: change off the law in {(g > 1).sum()} by up to {g.max():.2f}; main off in {(np.abs(v['main']['best_start_foods'] - law['5']['best_start_foods']) > 1).sum()}")
    raise AssertionError("\n".join(out))
