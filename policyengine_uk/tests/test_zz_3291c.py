"""Throwaway: check of the open rows of #3291, main beside the bundle."""

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from zz_3291_lib import ROOT, main_tree, run, show

UC = "uc_is_in_pregnancy_or_post_confinement_period"
NOM = "uc_is_responsible_carer"
FOOD = "best_start_foods_pregnancy_paid_weeks"
FAM = ["universal_credit", "council_tax_benefit", "scottish_child_payment", "household_net_income"]


def both(v):
    return {"2025": v, "2026": v}


def home(nation, profit, pay, rent, baby, child, nominated=None, exempt="2025", hours=(1900, 1000), age=(30, 30), partner=True, trader=None):
    people = {
        "trader": {"age": both(age[0]), "self_employment_income": both(profit), "hours_worked": both(hours[0]), "employment_status": both("FT_SELF_EMPLOYED"), "is_parent": both(True), **(trader or {})}
    }
    if exempt:
        people["trader"][UC] = {"2025": True, **({"2026": False} if exempt == "ended" else {})}
    if partner:
        people["partner"] = {"age": both(age[1]), "employment_income": both(pay), "hours_worked": both(hours[1]), "is_parent": both(True)}
    if child:
        people["child"] = {"age": both(8)}
    if baby is not None:
        people["baby"] = {"age": {"2025": 0, "2026": baby}}
    if nominated:
        for k in ("trader", "partner"):
            people[k][NOM] = {"2026": k == nominated}
    who = list(people)
    return {
        "people": people,
        "benunits": {"b": {"members": who, "would_claim_uc": both(True)}},
        "households": {"h": {"members": who, "region": both(nation), "rent": both(rent), "council_tax": both(1500)}},
    }


def pair(cases, read=FAM, years=(2026,)):
    jobs = [dict(situation=s, years=list(years), read=[(n, "household") for n in read]) for s in cases]
    return run(ROOT, jobs), run(main_tree(), jobs)


def together(homes):
    """One situation that holds every home. Each person gets every input (#3350)."""
    blank = {"age": both(30), "self_employment_income": both(0), "employment_income": both(0), "hours_worked": both(0), "employment_status": both("CHILD"), "is_parent": both(False), UC: {"2025": False}}
    ended = any("2026" in p.get(UC, {}) for h in homes for p in h["people"].values())
    named = any(NOM in p for h in homes for p in h["people"].values())
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        who = []
        for name, facts in h["people"].items():
            key = f"p{i}_{name}"
            who.append(key)
            s["people"][key] = {**blank, **({"employment_status": both("PT_EMPLOYED")} if name == "partner" else {}), **facts}
            if ended:
                s["people"][key][UC] = {"2025": facts.get(UC, {}).get("2025", False), "2026": False}
            if named:
                s["people"][key][NOM] = facts.get(NOM, {"2026": False})
        s["benunits"][f"b{i}"] = {**h["benunits"]["b"], "members": who}
        s["households"][f"h{i}"] = {**h["households"]["h"], "members": who}
    return s


def test_nomination_grid():
    keys = list(itertools.product(("NORTH_WEST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"), (-1000, 0, 4000, 12000), (0, 10000), (0, 9600), (0, 1, 2), (True, False)))
    ways = [(None, "2025"), ("trader", "ended"), ("partner", "ended"), (None, "ended"), (None, None), ("trader", "2025")]
    jobs = [dict(situation=together([home(*k, nominated=n, exempt=e) for k in keys]), years=[2026], read=[(x, "household") for x in FAM]) for n, e in ways]
    # The hand-worked home, alone and in the group.
    alone = ("NORTH_WEST", 4000, 10000, 0, 1, True)
    jobs.append(dict(situation=home(*alone), years=[2026], read=[(x, "household") for x in FAM]))
    n_all, o_all = run(ROOT, jobs), run(main_tree(), jobs)
    assert not any("ERR" in r for r in n_all + o_all), [r for r in n_all + o_all if "ERR" in r]
    split = lambda rs: [{x: rs[w][x][i : i + 1] for x in rs[w]} for i in range(len(keys)) for w in range(6)]
    new, old = split(n_all), split(o_all)
    lines = [f"%%%Nomination grid: {len(keys)} homes"]
    v = lambda r, n: r[n + " 2026"][0]
    j = keys.index(alone)
    lines.append(f"alone {o_all[6]} {n_all[6]}; in the group {old[6 * j]} {new[6 * j]}")
    count, worst = {}, []
    for i, k in enumerate(keys):
        n, o = new[6 * i : 6 * i + 6], old[6 * i : 6 * i + 6]
        for name in FAM:
            law_t, law_p = v(o[1], name), v(o[2], name)
            main, now = v(o[0], name), v(n[0], name)
            c = count.setdefault(name, dict(moved=0, trader_law_further=0, partner_law_nearer=0, partner_law_further=0, main_is_trader_law=0, now_is_main_ended=0, now_is_main_never=0, entered_exact=0))
            c["moved"] += abs(main - now) > 0.01
            c["trader_law_further"] += abs(now - law_t) > abs(main - law_t) + 0.01
            c["partner_law_nearer"] += abs(now - law_p) < abs(main - law_p) - 0.01
            c["partner_law_further"] += abs(now - law_p) > abs(main - law_p) + 0.01
            c["main_is_trader_law"] += abs(main - law_t) < 0.01
            c["now_is_main_ended"] += abs(now - v(o[3], name)) < 0.01
            c["now_is_main_never"] += abs(now - v(o[4], name)) < 0.01
            c["entered_exact"] += abs(v(n[5], name) - law_t) < 0.01
        worst.append((v(o[0], FAM[0]) - v(n[0], FAM[0]), k, [(v(o[0], x), v(n[0], x), v(o[1], x), v(o[2], x)) for x in FAM]))
    lines += [f"{a}: {b}" for a, b in count.items()]
    worst.sort(key=lambda t: -t[0])
    for w in worst[:6]:
        lines.append(f"largest {w[0]:.2f} {w[1]} (main, now, law trader, law partner) uc/ctr/scp/net {w[2]}")
    for nation in ("NORTH_WEST", "SCOTLAND", "WALES", "LONDON", "NORTHERN_IRELAND"):
        w = next(x for x in worst if x[1][0] == nation)
        lines.append(f"largest in {nation} {w[0]:.2f} {w[1]} {w[2]}")
    show(lines)


def test_others():
    lines = ["%%%Others: main -> now"]
    lone = dict(nation="WALES", profit=4000, pay=0, rent=0, child=False, partner=False)
    cases = {
        "lone trader, baby left out": home(baby=None, **lone),
        "lone trader, baby entered": home(baby=0, **lone),
        "lone trader, baby of 1 entered": home(baby=1, **lone),
        "lone trader, exemption ended, no baby": home(baby=None, exempt="ended", **lone),
        "lone trader, exemption again": home(baby=None, trader={UC: both(True)}, **{**lone, "exempt": None}),
        "lone trader who is a carer, entered": home(baby=None, trader={"is_carer_for_benefits": {"2026": True}}, **lone),
        "lone trader with LCW, entered": home(baby=None, trader={"uc_limited_capability_for_WRA": {"2026": True}}, **lone),
    }
    new, old = pair(cases.values(), years=(2025, 2026, 2027))
    for label, n, o in zip(cases, new, old):
        lines.append(f"{label}: " + (n.get("ERR") or o.get("ERR") or "; ".join(f"{k} {o[k]} -> {n[k]}" for k in n if "universal" in k or "net" in k)))
    food = {}
    for a, b in ((10, 20), (20, 10), (18, 18), (28, 2), (1, 35)):
        for entered in (True, False):
            weeks = {"2025": a, **({"2026": b} if entered else {})}
            food[f"food weeks {a} then {b}, second {'entered' if entered else 'blank'}"] = {
                "people": {"a": {"age": both(25), "employment_income": both(0), FOOD: weeks}},
                "benunits": {"b": {"members": ["a"], "would_claim_uc": both(True)}},
                "households": {"h": {"members": ["a"], "region": both("SCOTLAND")}},
            }
    new, old = pair(food.values(), read=["best_start_foods"], years=(2025, 2026, 2027))
    for label, n, o in zip(food, new, old):
        lines.append(f"{label}: " + (n.get("ERR") or o.get("ERR") or "; ".join(f"{k} {o[k]} -> {n[k]}" for k in n)))
    show(lines)
