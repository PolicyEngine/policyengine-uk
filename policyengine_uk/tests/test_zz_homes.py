import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "27a6b0f8ffd5ffb303eaf8357c525e35ccaa5865"
HERE = Path(__file__).parent
WAC = {2019: 0, 2022: 30.60, 2025: 36.55, 2026: 37.95}  # Sch 1 para 23 (2025: Merton's Sch 3 has the same)
AMOUNTS = {2022: (36.20, 51.60, 17.75, 25.35), 2025: (43.20, 61.65, 21.20, 30.25), 2026: (44.85, 64.00, 22.00, 31.40)}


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
        L.append(f"{v}: {len(m)} move, {lo:.2f} to {hi:.2f}; {nearer} nearer, {exact} equal my sum, {len(worse)} further; {still} of 150 not equal")
    for v, n, e in far[:14]:
        h = hs[int(n)]
        L.append(f"FAR {v} {n} {h['year']} {h['nation']} uc{h['uc']} base {base[n][v]:.2f} on {on[n][v]:.2f} own {own[n][v]:.2f} (main, award reported: {own[n].get('raw')}) " + str(h["adults"])[:330])
    for v in ("council_tax_reduction", "universal_credit", "esa_contrib", "income_tax", "housing_benefit"):
        bad = sorted((n for n in kind if abs(on[n][v] - own[n][v]) > 0.06), key=lambda n: -abs(on[n][v] - own[n][v]))
        for n in bad[:9]:
            h = hs[int(n)]
            L.append(f"OFF {v} {n} {h['year']} {h['nation']} uc{h['uc']} base {base[n][v]:.2f} on {on[n][v]:.2f} own {own[n][v]:.2f} " + str(h["adults"])[:330])
    pytest.fail("\n".join(L), pytrace=False)
