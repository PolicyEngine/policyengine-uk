import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "b49a44cd079000f66010beeeac4ea002acbd5a3c"
HERE = Path(__file__).parent
WAC = {2019: 0, 2022: 30.60, 2023: 33.70, 2024: 35.95, 2025: 36.55, 2026: 37.95}  # Sch 1 para 23 (2025: Merton's Sch 3 has the same)
AMOUNTS = {2022: (36.20, 51.60, 17.75, 25.35), 2023: (39.85, 56.80, 19.55, 27.90), 2024: (42.50, 60.60, 20.85, 29.75), 2025: (43.20, 61.65, 21.20, 30.25), 2026: (44.85, 64.00, 22.00, 31.40)}


def scottish_reduction(h, own, rates, law=True):
    """SSI 2021/249: 1,500 less 20% of income above the applicable amount."""
    year = h["year"]
    adults = h["adults"]
    s = len(adults) > 1
    dp, edp = AMOUNTS[year][s], AMOUNTS[year][2 + s]
    due = any(a.get("is_disabled_for_benefits") or "pip_dl_category" in a for a in adults)
    high = any("pip_dl_category" in a for a in adults)
    has_uc = own["council_tax_reduction_working_age_has_universal_credit"] > 0
    rate = {"s": rates[year][2], "w": WAC[year] * law, None: 0}
    group = [None if "_weeks" not in a else "s" if a["_weeks"][0] else "w" if a["_weeks"][1] else "a" for a in adults]
    start = [a.get("_weeks", (0, 0, 0))[2] for a in adults]

    def week(w, me):
        # The group in week w: still in assessment, or the main phase.
        now = [None if g is None else "a" if w < b or g == "a" else g for g, b in zip(group, start)]
        others = [g for i, g in enumerate(now) if i != me]
        looked = now if has_uc else [now[me]]
        lcw = any(g in (("s", "w", "a") if law else "s") for g in looked if g)
        support = "s" in looked
        premium = due and not lcw
        both = [now[me]] + others
        if premium:
            part = 0
        elif has_uc:
            part = max(rate.get(g, 0) for g in both)
        elif group[me] == "w" and not law:
            part = 0
        else:
            part = rate.get(now[me], 0) or max([rate.get(g, 0) for g in others] + [0])
        return dp * premium + edp * (high or support) + part

    named = [i for i, a in enumerate(adults) if a.get("is_council_tax_reduction_applicant")]
    extra = max(sum(week(w, me) for w in range(52)) for me in (named or range(len(adults))))
    base = own["council_tax_reduction_working_age_applicable_amount"] - 52 * (dp * due + edp * high)
    over = max(own["council_tax_reduction_working_age_applicable_income"] - base - extra, 0)
    return max(1_500 - 0.2 * over, 0), base + extra


# Days, then basic, second adult, 30 hours, child, family; the threshold and that of
# Child Tax Credit alone. Each element is rounded up to the penny by the day.
TC = {
    2019: (366, 1_960, 2_010, 810, 2_780, 545, 6_420, 16_105),
    2023: (366, 2_280, 2_340, 950, 3_235, 545, 7_455, 18_725),
    2024: (365, 2_435, 2_500, 1_015, 3_455, 545, 7_955, 19_995),
}


def tax_credits(fam, year, income):
    """SI 2002/2008 regs 7 and 8 in pence: (working, child). No other passport:
    contributory ESA rules out Income Support."""
    days, basic, second, thirty, child, family, low, high = TC[year]
    a_day = lambda x: days * -(-x * 100 // days)
    worker = len(fam["adults"]) > 1
    w = worker * (a_day(basic) + a_day(second) + a_day(thirty))
    c = bool(fam["kids"]) * a_day(family) + len(fam["kids"]) * a_day(child)
    i = round(income * 100)
    cut = lambda over: max(over, 0) * 41 // 100
    low, high = low * 100, high * 100
    working = max(w - cut(i - low), 0)
    if worker:
        high = max(high, low - (-w * 100 // 41))
        working_c = max(c - cut(i - high), 0)
    else:
        working_c = max(c - cut(i - high), 0)
    if working + working_c < 2_600:
        return 0, 0
    return working / 100, working_c / 100


def test_homes(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_homes

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_homes.py"
    script.write_text((HERE / "zz_homes.py").read_text())
    jobs = []
    for mode, tree in (("base", old), ("off", HERE.parents[1]), ("on", HERE.parents[1]), ("own", old)):
        out = tmp_path / f"{mode}.json"
        jobs.append(subprocess.Popen([sys.executable, str(script), mode, str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, stderr=subprocess.PIPE, text=True))
    for j in jobs:
        err = j.communicate()[1]
        assert j.returncode == 0, err[-1500:]
    base, off, on, own = (json.load(open(tmp_path / f"{m}.json")) for m in ("base", "off", "on", "own"))
    L = [f"base {base.pop('_file')[-40:]} on {on.pop('_file')[-40:]}"]
    off.pop("_file"), own.pop("_file")
    hs = zz_homes.homes()
    moved = [n for n in base if off[n] != base[n]]
    L.append(f"switch off: {len(moved)} of {len(base)} homes differ from base (exact)")
    others = [n for n in base if not hs[int(n)]["kind"]]
    L.append(f"switch on: {sum(on[n] != base[n] for n in others)} of {len(others)} homes without the facts differ (exact)")
    kind = [n for n in base if hs[int(n)]["kind"]]
    changed = [n for n in kind if any(abs(on[n][v] - base[n][v]) > 0.01 for v in zz_homes.OUT)]
    L.append(f"switch on: {len(changed)} of {len(kind)} homes with the facts move")
    L.append("--- tax credit homes")
    count = dict(families=0, entered=0, relevant=0, award=0, moved=0, nearer=0, further=0, kept=0)
    lo = hi = 0
    bad = []
    for n in kind:
        h = hs[int(n)]
        if not h["tax"]:
            continue
        for f, fam in enumerate(h["fams"]):
            income = zz_homes.relevant(fam, h["year"])
            seen = on[n]["fam_" + zz_homes.RELEVANT][f]
            tested = fam["entry"].get(zz_homes.APPLICABLE, income)
            hand = sum(tax_credits(fam, h["year"], tested))
            now, before = (m[n]["fam_working_tax_credit"][f] + m[n]["fam_child_tax_credit"][f] for m in (on, base))
            entered = fam["entry"].get(zz_homes.PREVIOUS, -1) >= 0
            count["families"] += 1
            count["entered"] += entered
            count["relevant"] += abs(seen - income) < 0.006
            count["award"] += abs(now - hand) < 0.006
            if not entered:
                count["kept"] += seen == base[n]["fam_" + zz_homes.RELEVANT][f] and now == before
            if abs(now - before) > 0.005:
                count["moved"] += 1
                lo, hi = min(lo, now - before), max(hi, now - before)
                count["nearer"] += abs(now - hand) < abs(before - hand)
                count["further"] += abs(now - hand) > abs(before - hand)
            if abs(seen - income) >= 0.006 or abs(now - hand) >= 0.006:
                bad.append(f"TC {n}.{f} {h['year']} relevant {seen:.2f} hand {income:.2f} award {now:.2f} hand {hand:.2f} base {before:.2f} {fam}"[:420])
    L.append(f"{count}; award moves {lo:.2f} to {hi:.2f}")
    gap = lambda n, f: (lambda a: max(a) - min(a))([x["age"] for x in hs[int(n)]["fams"][f]["adults"]])
    wide = {f"{n}.{f}" for n in kind if hs[int(n)]["tax"] for f in range(len(hs[int(n)]["fams"])) if gap(n, f) >= 20}
    off_hand = {b.split()[1] for b in bad}
    L.append(f"off the hand sum {len(off_hand)}; couples 20 or more years apart {len(wide)}; both {len(off_hand & wide)}")
    L += [f"UNEXPLAINED {b}" for b in bad if b.split()[1] not in wide]
    for what in (zz_homes.CURRENT, zz_homes.RELEVANT, zz_homes.APPLICABLE):
        same_off = sum(off[n]["fam_" + what] == base[n]["fam_" + what] for n in base)
        L.append(f"{what}: switch off equal in {same_off} of {len(base)}")
    few = [n for n in kind if hs[int(n)]["tax"] and hs[int(n)]["fams"][-1]["entry"] != hs[int(n)]["fams"][0]["entry"]]
    L.append(f"homes with two families and different entries: {len(few)}")
    # Two families in Scotland: no reduction by hand, so leave them out below.
    kind = [n for n in kind if not (len(hs[int(n)]["fams"]) > 1 and hs[int(n)]["nation"] == "SCOTLAND")]
    L.append(f"--- against the base with the award, its group and the relevant income entered, {len(kind)} homes")
    scots = same = 0
    odd = []
    for n in kind:
        h = hs[int(n)]
        if h["nation"] == "SCOTLAND" and h["year"] >= 2022:
            scots += 1
            stated, amount = scottish_reduction(h, own[n], zz_homes.RATES, law=False)
            if abs(on[n]["council_tax_reduction"] - stated) <= 0.06:
                same += 1
            else:
                odd.append(f"ODD {n} {stated:.2f} " + str({k: round(x, 2) for k, x in on[n].items() if "council" in k}) + str(h)[:420])
            new, amount = scottish_reduction(h, own[n], zz_homes.RATES)
            own[n]["raw"] = own[n]["council_tax_reduction"]
            own[n]["household_net_income"] += new - own[n]["council_tax_reduction"]
            own[n]["household_benefits"] += new - own[n]["council_tax_reduction"]
            own[n]["council_tax_reduction"] = new
            own[n]["amount"] = amount
    L.append(f"Scottish homes with a reduction by hand: {scots}; {same} equal the sum without the work-related component")
    L += odd[:8]
    far = []
    for v in zz_homes.OUT:
        d = {n: on[n][v] - base[n][v] for n in kind}
        m = [n for n in kind if abs(d[n]) > 0.01]
        e1 = {n: abs(base[n][v] - own[n][v]) for n in m}
        e2 = {n: abs(on[n][v] - own[n][v]) for n in m}
        nearer = sum(e2[n] < e1[n] - 0.01 for n in m)
        exact = sum(e2[n] <= 0.06 for n in m)
        worse = [n for n in m if e2[n] > e1[n] + 0.01]
        far += [(v, n, e2[n]) for n in worse]
        lo, hi = min([d[n] for n in m] + [0]), max([d[n] for n in m] + [0])
        still = sum(abs(on[n][v] - own[n][v]) > 0.06 for n in kind)
        L.append(f"{v}: {len(m)} move, {lo:.2f} to {hi:.2f}; {nearer} nearer, {exact} equal my sum, {len(worse)} further; {still} of {len(kind)} not equal")
    for v, n, e in far[:6]:
        h = hs[int(n)]
        L.append(f"FAR {v} {n} {h['year']} {h['nation']} uc{h['uc']} base {base[n][v]:.2f} on {on[n][v]:.2f} own {own[n][v]:.2f} (main, award reported: {own[n].get('raw')}) " + str(h["adults"])[:200])
    for v in ("council_tax_reduction", "universal_credit", "esa_contrib", "income_tax", "housing_benefit", "tax_credits"):
        bad = sorted((n for n in kind if abs(on[n][v] - own[n][v]) > 0.06), key=lambda n: -abs(on[n][v] - own[n][v]))
        for n in bad[:9]:
            h = hs[int(n)]
            L.append(f"OFF {v} {n} {h['year']} {h['nation']} uc{h['uc']} base {base[n][v]:.2f} on {on[n][v]:.2f} own {own[n][v]:.2f} " + str([f["entry"] for f in h["fams"]])[:80] + (f"sum without the component {scottish_reduction(h, own[n], zz_homes.RATES, law=False)[0]:.2f} " if h["nation"] == "SCOTLAND" and h["year"] >= 2022 else "") + str(h["adults"])[:330])
    assert len(L) < 120
    print("HOMES\n" + "\n".join(L))
    pytest.fail("see the captured output", pytrace=False)
