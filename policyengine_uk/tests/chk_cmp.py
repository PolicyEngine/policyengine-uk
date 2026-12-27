"""Main, this branch and the law on the same made-up homes. Throwaway."""
import collections
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from chk_draw import Y, homes, situation  # noqa: E402

MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
LEN = [1, 5, 1, 5]
PART = [k for k, n in enumerate(LEN) for _ in range(n)]
START = [dt.date(2021 + (k + 3) // 12, (k + 3) % 12 + 1, 6) for k in range(14)]
D = dt.timedelta(days=1)
CHILDCARE = ("targeted_childcare_entitlement", "extended_childcare_entitlement", "universal_childcare_entitlement")


def main_tree():
    root = HERE.parents[1]
    tree = Path(tempfile.gettempdir()) / "main_tree"
    import fcntl
    with open(str(tree) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (tree / "done").exists():
            subprocess.run(["git", "-C", str(root), "fetch", "--quiet", "--depth=1", "origin", MAIN], check=True)
            subprocess.run(["git", "-C", str(root), "worktree", "add", "--quiet", "--detach", str(tree), MAIN], check=True)
            (tree / "done").write_text("x")
    return tree


def side(**job):
    out = tempfile.mktemp(suffix=".npz")
    env = {**os.environ, "PYTHONPATH": str(main_tree())}
    r = subprocess.run([sys.executable, str(HERE / "chk_side.py"), json.dumps({**job, "out": out})], env=env, capture_output=True, text=True)
    assert r.returncode == 0, "SIDE " + r.stderr[-1500:]
    z = dict(np.load(out))
    assert "main_tree" in str(z["origin"][0]), z["origin"]
    return z, r.stdout


def weeks(on):
    total, k = 0, 0
    while k < 12:
        if on[k]:
            j = k
            while j < 12 and on[j]:
                j += 1
            total += -(-(START[j] - START[k]).days // 7)
            k = j
        else:
            k += 1
    return min(total, 52)


def compare(count, seed, reform=None, only=None, custom=None, mode="any", **more):
    from policyengine_uk import Simulation

    drawn = homes(count, seed, mode)
    if only is not None:
        drawn = [drawn[i] for i in only]
    if custom:
        drawn = custom
    z, text = side(count=count, seed=seed, reform=reform, only=only, custom=custom, mode=mode, **more)
    names = [n for _, u, _ in drawn for n in u]
    here = Simulation(situation=situation(drawn), **({"reform": reform} if reform else {}))
    VARS = [k[5:] for k in z if k.startswith("main|") and "|U|" not in k]
    h = {v: np.asarray(here.calculate(v, Y, map_to="household"), float) for v in VARS}
    forgoes = np.asarray(here.calculate("forgoes_universal_credit_for_tax_free_childcare", Y))
    halves = np.zeros(len(forgoes), int)
    whole = np.asarray(here.calculate("uc_counts_the_whole_year", Y))
    unit = here.populations["benunit"]
    old = unit.members("has_attained_state_pension_credit_qualifying_age", Y)
    of = lambda v: np.asarray(here.calculate(v, Y))
    elig = of("is_uc_eligible") & of("claims_universal_credit")
    kinds = {"carer": elig & (of("uc_carer_element") > 0), "couple": of("is_mixed_age_couple")}
    H, U, mo, hu, hp = len(drawn), len(names), z["member_of"], z["home_of_unit"], z["home_of_person"]
    chooser, T, award = z["chooser"], z["T"], z["awards"][:, :, 1]
    n_choosers = np.bincount(hu, chooser, minlength=H)

    def law_for(forgo, half):
        """What each payment comes to by law where each family makes the claim given."""
        claims = np.array([[not forgo[u] and not (half[u] == 1 and k < 2) and not (half[u] == 2 and k > 1) for k in range(4)] for u in range(U)])
        home_none = np.zeros((H, 4), bool)
        for u in np.flatnonzero(chooser):
            home_none[hu[u]] |= ~claims[u]
        mixed = np.zeros(H, bool)
        for u in np.flatnonzero(chooser):
            mixed[hu[u]] |= bool((home_none[hu[u]] != ~claims[u]).any())

        def at(v, k, own=False):
            key = f"|U|{v}" if own else f"|{v}"
            a, b = z[f"claim{k}{key}"], z[f"none{k}{key}"]
            w = home_none[:, k]
            if own:
                w = w[hu] if len(a) == U else w[hp]
            return np.where(w, b, a)

        law = {v: sum(n * at(v, k) for k, n in enumerate(LEN)) / 12 for v in VARS}
        plain = {v: law[v].copy() for v in VARS}
        on = [[bool(award[u, PART[m]] > 0 and claims[u, PART[m]]) for m in range(12)] for u in range(U)]
        tfc = np.zeros(H)
        for u in np.flatnonzero(chooser):
            q = sum(not any(on[u][s:s + 3]) for s in (0, 3, 6, 9))
            most = max(z[f"none{k}|tax_free_childcare"][hu[u]] for k in range(4)) if n_choosers[hu[u]] == 1 else T[u]
            tfc[hu[u]] += most * q / 4
        law["tax_free_childcare"] = tfc
        scp = np.zeros(H)
        s = [at("scottish_child_payment", k, True) for k in range(4)]
        for p in np.flatnonzero(np.maximum.reduce(s) > 0):
            got = [s[PART[m]][p] > 0 for m in range(12)]
            scp[hp[p]] += max(x[p] for x in s) * (1 if all(got) else weeks(got) / 52)
        law["scottish_child_payment"] = scp
        bsf = np.zeros(H)
        s = [at("best_start_foods", k, True) for k in range(4)]
        for p in np.flatnonzero(np.maximum.reduce(s) > 0):
            least, most = min(x[p] for x in s), max(x[p] for x in s)
            u = mo[p]
            gets = [s[PART[m]][p] > least for m in range(12)]
            mine = [g and o for g, o in zip(gets, on[u])]
            other = [g and not o for g, o in zip(gets, on[u])]
            a, b = [mine[0]] * 2 + mine, [other[0]] * 2 + other
            months_old = int(z["age"][p]) * 12 + int(round(z["months_since_last_birthday"][p]))  # at the middle of the year
            paid = tot = 0
            for m in range(12):
                now = months_old + (m - 6)
                w = 0 if now < 0 or now >= 36 else 2 if now < 12 else 1
                if z["age"][p] >= 14: w = 1
                tot += w
                paid += w * bool(a[m] or a[m + 1] or other[m] or b[m] or b[m + 1])
            bsf[hp[p]] += least + (most - least) * (paid / tot if tot else 0)
        law["best_start_foods"] = bsf
        law["northern_ireland_energy_payment"] = at("northern_ireland_energy_payment", 3)
        for v in ("winter_fuel_allowance", "winter_fuel_payment"):
            if v in law:
                law[v] = at(v, 1)
        for v in CHILDCARE:
            if v in law:
                law[v] = (2 * at(v, 1) + at(v, 3)) / 3
        if "best_start_grant" in law:
            s = [at("best_start_grant", k) for k in range(4)]
            law["best_start_grant"] = np.maximum.reduce(s)
        taxes = {t for t in VARS if t in TAXES}
        net = law["household_net_income"]
        for v in VARS:
            if v in ("household_net_income", "household_market_income", "pension_contributions"):
                continue
            net = net + (law[v] - plain[v]) * (-1 if v in taxes else 1)
        law["household_net_income"] = net
        return law, mixed

    from policyengine_uk.programs import budget_variables
    TAXES = set(budget_variables("tax"))
    law, mixed = law_for(forgoes, halves)
    main_law, _ = law_for(z["main_forgoes"], np.zeros(U, int))
    b = {v: z[f"main|{v}"] for v in VARS}
    options = [law_for(np.full(U, f), np.full(U, q))[0]["household_net_income"] for f, q in ((True, 0), (False, 0), (False, 1), (False, 2))]
    kept = np.bincount(hu, whole, minlength=H) > 0
    varies = [v for v in VARS if any(np.abs(z[f"claim{k}|{v}"] - z[f"claim0|{v}"]).max() > 0.02 for k in range(1, 4))]
    months = sum(n * (award[:, k] > 0) for k, n in enumerate(LEN))
    total = sum(n * award[:, k] for k, n in enumerate(LEN)) / 100
    year_award = of("uc_maximum_amount") - 0.63 * of("uc_earned_income") - of("uc_unearned_income")
    home = lambda f: np.bincount(hu, f, minlength=H) > 0
    la = [q[2].get("local_authority") for q in drawn]
    kind = {k: home(v) for k, v in kinds.items()}
    kind["oxford"] = kept & np.array([x == "OXFORD" for x in la]) & ~kind["carer"] & ~kind["couple"]
    kind["topup"] = kept & home((T > 0) & (months > 0))
    kind["ctr"] = kept & home((months > 0) & (year_award <= 0) & (T == 0))
    new = home((months > 0) & (year_award <= 0))
    exact = np.ones(H, bool)
    for v in VARS:
        exact &= h[v] == b[v]
    more = dict(kind=kind, new=new, exact=exact, months=np.array([max([0, *months[hu == i]]) for i in range(H)]), main_award=np.bincount(hu, z["main_award"], minlength=H), total=np.bincount(hu, total * elig, minlength=H))
    return dict(more=more, drawn=drawn, h=h, b=b, law=law, main_law=main_law, z=z, mixed=mixed, kept=kept, varies=varies, forgoes=forgoes, halves=halves, text=text, options=options, VARS=VARS, hu=hu)


NET = "household_net_income"


def show(x, i):
    b, h, law = x["b"], x["h"], x["law"]
    return " ".join(f"{v[:22]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in x["VARS"] if max(abs(b[v][i] - law[v][i]), abs(h[v][i] - law[v][i])) > .02)


def home_text(x, i):
    p, u, h = x["drawn"][i]
    return json.dumps([p, u, h], separators=(",", ":")).replace('"', "").replace("employment_income", "emp").replace("months_since_last_birthday", "msb")


def summary(x, tag, tol=0.02, most=14):
    b, h, law, ml = x["b"], x["h"], x["law"], x["main_law"]
    d = h[NET] - b[NET]
    fb, fh = np.abs(b[NET] - law[NET]), np.abs(h[NET] - law[NET])
    moved = np.zeros(len(d), bool)
    for v in x["VARS"]:
        moved |= np.abs(h[v] - b[v]) > .005
    ok = ~x["mixed"]
    n = collections.OrderedDict(homes=len(d), scot=sum(q[2]["region"] == "SCOTLAND" for q in x["drawn"]), moved=int(moved.sum()), up=int((d > .005).sum()), down=int((d < -.005).sum()), equal=int((moved & (fh <= .13)).sum()), offmoved=int((moved & (fh > .13)).sum()), further=int((ok & (fh > fb + tol) & (fh > .13)).sum()), kept=int(x["kept"].sum()), mixed=int(x["mixed"].sum()), dist_b=round(float(fb.sum()), 2), dist_h=round(float(fh.sum()), 2), max_full_off=float(x["z"]["full_off"][0]))
    m, kept, taken = x["more"], x["kept"], np.zeros(len(d), bool)
    parts = []
    for k in ("carer", "couple", "oxford", "topup", "ctr"):
        mine = kept & m["kind"][k] & ~taken
        taken |= mine
        would = np.abs(law[NET] - b[NET]) > .13
        parts.append(f"{k} {int(mine.sum())} (law differs {int((mine & would).sum())})")
    lines = [f"SUM {tag} {json.dumps(n)}", "VARIES " + " ".join(x["varies"]),
        f"KEPT {int(kept.sum())}: " + ", ".join(parts) + f", other {int((kept & ~taken).sum())}; not equal to main to the bit {int((kept & ~m['exact']).sum())}",
        f"NEW awards {int(m['new'].sum())}, of them kept {int((m['new'] & kept).sum())}; not kept, no move {int((~kept & m['exact']).sum())}; WITH award not kept {int((~kept & (m['main_award'] > 0)).sum())}"]
    lost = kept & m["kind"]["ctr"] & (law[NET] > b[NET] + .13)
    lines.append(f"CTR-KEPT that would gain by law {int(lost.sum())}, by {float(((law[NET] - b[NET]) * lost).sum()):.0f}; that would lose {int((kept & m['kind']['ctr'] & (law[NET] < b[NET] - .13)).sum())}")
    # Tighter tests for a first award: main's own reduction for those months.
    c = m["kind"]["ctr"] & kept
    share = m["months"] / 12 * b["council_tax_benefit"]
    scp = law["scottish_child_payment"] - b["scottish_child_payment"]
    gain = law[NET] - b[NET]
    for tag2, brings in (("award", m["total"]), ("award+scp", m["total"] + scp)):
        q = c & (brings < share - .005)
        lines.append(f"TIGHT {tag2}: kept {int(q.sum())} of {int(c.sum())}, of the kept lose {int((q & (gain < -.13)).sum())}, gain {int((q & (gain > .13)).sum())} by {float((gain * q * (gain > 0)).sum()):.0f}; let through {int((c & ~q).sum())}, of them lose {int((c & ~q & (gain < -.13)).sum())} main reduction nil {int((c & (b['council_tax_benefit'] == 0)).sum())}")
    for i in np.flatnonzero(c & (gain < -.13))[:4]:
        lines.append(f"LOSER {x['drawn'][i][2]['region']} {x['drawn'][i][2].get('local_authority')} months {m['months'][i]:.0f} award {m['total'][i]:.2f} ctr {b['council_tax_benefit'][i]:.2f}>{law['council_tax_benefit'][i]:.2f} gain {gain[i]:.2f}")
    far = collections.Counter()
    worst = []
    for v in x["VARS"]:
        bad = ok & (np.abs(h[v] - law[v]) > np.abs(b[v] - law[v]) + tol) & (np.abs(h[v] - law[v]) > .13)
        if bad.any():
            far[v] = int(bad.sum())
            worst += [i for i in np.flatnonzero(bad)]
    lines.append(f"FAR {dict(far)}")
    reg = np.array([q[2]["region"] for q in x["drawn"]])
    nation = np.where(np.isin(reg, ["SCOTLAND", "WALES", "NORTHERN_IRELAND"]), reg, "ENGLAND")
    nopay = np.array([all(p.get("employment_income", 0) == 0 for p in q[0].values()) for q in x["drawn"]])
    lines.append("NATIONS " + " ".join(f"{r}:{int((moved & (nation == r)).sum())}/{int((nation == r).sum())}" for r in sorted(set(nation))) + f" nopay {int((moved & nopay).sum())} up {float(d.max()):.2f} down>12 {int((d < -12).sum())} most {float(d.min()):.2f} | distance of those that move {float(fb[moved].sum()):.0f}>{float(fh[moved].sum()):.0f} | kept that law moves {int((x['kept'] & (fb > .13)).sum())}")
    for i in np.argsort(d)[:3]:
        if d[i] < -12:
            lines.append(f"DOWN {d[i]:.2f} {reg[i]} " + show(x, i)[:300])
    # A family that would do better with the claim it has on main, by law.
    worse = ok & (law[NET] < ml[NET] - .13)
    better_main = worse & (np.abs(b[NET] - ml[NET]) <= .13)
    lines.append(f"STATS " + " ".join(f"{v[:24]}:{int((h[v]-b[v] > .005).sum())}/{float((h[v]-b[v]).max()):.2f}/{int((h[v]-b[v] < -.005).sum())}/{float((h[v]-b[v]).min()):.2f}" for v in x["VARS"] if (np.abs(h[v]-b[v]) > .005).any()))
    lines.append(f"CHOICE worse_than_mains_choice={int(worse.sum())} and_main_was_lawful={int(better_main.sum())} most={float((ml[NET] - law[NET])[ok].max()):.2f}")
    for i in np.argsort(-(ml[NET] - law[NET]) * ok)[:4]:
        if ml[NET][i] - law[NET][i] > .13:
            lines.append(f"C {i} loss {ml[NET][i] - law[NET][i]:.2f} main {b[NET][i]:.2f} here {h[NET][i]:.2f} mainchoice {ml[NET][i]:.2f} " + show(x, i)[:260])
    best = np.maximum.reduce(x["options"])
    harm = ok & (h[NET] < b[NET] - .13) & (best > h[NET] + .13) & ~x["kept"]
    lost = np.minimum(b[NET], best) - h[NET]
    lines.append(f"HARM a choice that leaves less than main and than another claim: {int(harm.sum())} most {float(np.where(harm, lost, 0).max()):.2f} main_was_none={int((harm & (np.abs(b[NET] - x['options'][0]) < .13)).sum())} by region {dict(collections.Counter(x['drawn'][i][2]['region'] for i in np.flatnonzero(harm)))}")
    for i in np.argsort(-np.where(harm, lost, 0))[:3]:
        if harm[i]:
            t = f"H {i} main {b[NET][i]:.2f} here {h[NET][i]:.2f} none/whole/second/first {'/'.join(f'{o[i]:.2f}' for o in x['options'])} " + show(x, i) + " || " + home_text(x, i)
            lines += [t[j:j + 380] for j in range(0, min(len(t), 1140), 380)]
    bad = ok & (fh > .13)
    order = [*dict.fromkeys([*np.flatnonzero(ok & (fh > fb + tol) & (fh > .13)), *worst, *np.flatnonzero(bad)[np.argsort(-fh[bad])]])]
    for i in order[:most]:
        t = f"OFF {i}{' KEPT' if x['kept'][i] else ''} net {b[NET][i]:.2f}/{h[NET][i]:.2f}/{law[NET][i]:.2f} " + show(x, i) + " || " + home_text(x, i)
        lines += [t[j:j + 380] for j in range(0, min(len(t), 1140), 380)]
    return lines
