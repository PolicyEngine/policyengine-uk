"""Throwaway comparison, not for merging."""
import datetime
import zlib
from collections import Counter, defaultdict

import numpy as np
import pytest

from policyengine_uk import Simulation

D = datetime.date
C1 = "gov.hmrc.national_insurance.class_1."
RATE = C1 + "employer_scale[1].rate"
# monthly ST, monthly UST, annual ST, weekly UST x 52 as main reads it
LAW = {2015: (676, 3532, 156 * 52, 815 * 52), 2016: (676, 3583, 156 * 52, 827 * 52), 2017: (680, 3750, 157 * 52, 866 * 52),
       2018: (702, 3863, 162 * 52, 892 * 52), 2019: (719, 4167, 166 * 52, 962 * 52), 2020: (732, 4167, 169 * 52, 962 * 52),
       2021: (737, 4189, 170 * 52, 966.73 * 52)}
for y in (2022, 2023, 2024):
    LAW[y] = (758, 4189, 175 * 52, 966.73 * 52)
for y in range(2025, 2031):
    LAW[y] = (417, 4189, 96.153846 * 52, 966.73 * 52)


def age_on(b, d):
    m, dd = (2, 28) if (b.month, b.day) == (2, 29) and d.year % 4 else (b.month, b.day)
    return d.year - b.year - ((d.month, d.day) < (m, dd))


def paydays(y):
    f = [D(y, m, 1) for m in range(5, 13)] + [D(y + 1, m, 1) for m in range(1, 5)]
    return [x - datetime.timedelta(days=1) for x in f]


def law(y, b, earn, app):
    """Monthly: reg 11 limits, reg 12 rounding, dated rate."""
    st, ust = LAW[y][:2]
    pen = round(float(earn) * 100)
    q, extra = divmod(max(pen, 0), 12)
    tot = 0
    for i, d in enumerate(paydays(y)):
        a = age_on(b, d)
        if a < 16:
            continue
        r = 1500 if y >= 2025 else 1505 if y == 2022 and d < D(2022, 11, 6) else 1380
        lim = ust if a < 21 or (app and y >= 2016 and a < 25) else st
        tot += (max(q + (i < extra) - lim * 100, 0) * r + 4999) // 10000
    return tot / 100


def old(y, b, earn, app):
    a = age_on(b, D(y, 10, 6))
    if a < 16:
        return 0.0
    r = 0.15 if y >= 2025 else 0.1505 if y == 2022 else 0.138
    lim = LAW[y][3] if a < 21 or (app and y >= 2016 and a < 25) else LAW[y][2]
    return r * max(earn - lim, 0)


def crosses(y, b, app):
    p = paydays(y)
    lo, hi = age_on(b, p[0]), age_on(b, p[-1])
    return [k for k in (16, 21, 25) if lo < k <= hi and (k != 25 or (app and y >= 2016))]


def homes(y, n, seed):
    rng = np.random.default_rng(seed)
    out = []
    pays = [0, -300, 4990, 5000, 5004, 5012, 8112, 9100, 12570, 16000, 24000.55, 33333.33, 45000, 50004, 50268, 50270, 50280, 60000, 125000, 400000]
    for i in range(n):
        units = []
        for u in range(1 + (rng.random() < 0.4)):
            m = []
            for j in range(int(rng.integers(1, 5))):
                a = int(rng.choice([15, 16, 20, 21, 24, 25, 25, 14, 30, 45, 67, 70]))
                b = D(y - a, 10, 6) - datetime.timedelta(days=int(rng.integers(0, 365)))
                if rng.random() < 0.06:
                    b = D(b.year, 4, int(rng.choice([5, 6, 7, 30])))
                p = {"dob": b, "app": bool(rng.random() < 0.4), "pay": float(rng.choice(pays)) if rng.random() < 0.7 else round(float(rng.uniform(1000, 90000)), 2)}
                x = {}
                if rng.random() < 0.25:
                    x["self_employment_income"] = round(float(rng.normal(5000, 9000)), 2)
                if rng.random() < 0.2:
                    x["private_pension_income"] = round(float(rng.uniform(0, 20000)), 2)
                if rng.random() < 0.2:
                    x["statutory_sick_pay"] = round(float(rng.uniform(0, 3000)), 2)
                if rng.random() < 0.25:
                    x["employer_pension_contributions"] = round(float(rng.uniform(0, 6000)), 2)
                if rng.random() < 0.2 and p["pay"] > 0:
                    x["pension_contributions_via_salary_sacrifice"] = round(float(rng.uniform(0, 7000)), 2)
                if rng.random() < 0.1:
                    x["pension_contributions_via_bonus_sacrifice"] = round(float(rng.uniform(0, 7000)), 2)
                p["x"] = x
                m.append(p)
            units.append(m)
        out.append((units, str(rng.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))))
    return out


def sim(y, hs, reform=None):
    P, B, H = {}, {}, {}
    flat = []
    for i, (units, c) in enumerate(hs):
        al = []
        for u, m in enumerate(units):
            ns = []
            for j, p in enumerate(m):
                n = f"p{i}_{u}_{j}"
                ns.append(n)
                flat.append(p)
                P[n] = {"age": {y: age_on(p["dob"], D(y, 10, 6))}, "date_of_birth": {y: int(p["dob"].strftime("%Y%m%d"))},
                        "employment_income": {y: p["pay"]}, "is_apprentice": {y: p["app"]}, **{k: {y: v} for k, v in p["x"].items()}}
            B[f"b{i}_{u}"] = {"members": ns}
            al += ns
        H[f"h{i}"] = {"members": al, "country": {y: c}}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform), flat


def v(s, n, y):
    return np.asarray(s.calculate(n, y), dtype=np.float64)


def general(lines):
    worst, tot = [], Counter()
    big = Counter()
    for y in range(2015, 2031):
        hs = homes(y, 160, y)
        s, fl = sim(y, hs)
        ni = v(s, "ni_class_1_employer", y)
        e = v(s, "ni_class_1_income", y)
        inc = np.asarray(s.calculate("household_net_income", y), dtype=np.float32)
        o = np.array([old(y, p["dob"], x, p["app"]) for p, x in zip(fl, e)])
        l = np.array([law(y, p["dob"], x, p["app"]) for p, x in zip(fl, e)])
        cr = [crosses(y, p["dob"], p["app"]) for p in fl]
        ch = np.abs(ni - o) > 0.02
        c = np.array([bool(k) for k in cr])
        dmain, dnew = np.abs(o - l), np.abs(ni - l)
        nm = f"{y}: n={len(ni)} sumNI={ni.sum():.2f} oldformula={o.sum():.2f} law={l.sum():.2f} moved={ch.sum()} up={(ni-o>0.02).sum()} down={(ni-o<-0.02).sum()} movedNoCross={(ch & ~c).sum()} crossErrMain={dmain[c].sum():.0f} crossErrHere={dnew[c].sum():.0f} maxHere={dnew[c].max():.2f} worse>.30={((dnew>dmain+0.30)&ch).sum()} worse={((dnew>dmain+0.01)&ch).sum()} netcrc={zlib.crc32(inc.tobytes())}"
        lines.append("G " + nm)
        for i in np.where((dnew > dmain + 0.02) & ch)[0]:
            worst.append((dnew[i] - dmain[i], f"{y} b{fl[i]['dob']} app{int(fl[i]['app'])} e{e[i]:.2f} main{o[i]:.2f} here{ni[i]:.2f} law{l[i]:.2f} {cr[i]}"))
    worst.sort(reverse=True)
    for w in worst[:14]:
        lines.append(f"W {w[0]:.2f} {w[1]}")


def edge(lines):
    """Everyone at and around each limit, every month of birth, law against main and here."""
    for y in range(2015, 2027):
        st, ust, ast, aust = LAW[y]
        pays = [x + d for x in (ast, aust, st * 12, ust * 12, LAW[y][3], (42385 if y == 2015 else 50270)) for d in (-1, 0, 1, 12)] + [30000, 80000]
        ps = []
        for turn, app in ((16, 0), (16, 1), (21, 0), (21, 1), (25, 1), (25, 0)):
            for m in range(1, 13):
                yy = y if m >= 4 else y + 1
                for d in (5, 6, 28):
                    for p in pays:
                        ps.append({"dob": D(yy - turn, m, d), "app": bool(app), "pay": float(round(p, 2)), "x": {}})
        ps = [p for p in ps if 0 <= age_on(p["dob"], D(y, 10, 6))]
        hs = [([ps[i:i + 4]], "ENGLAND") for i in range(0, len(ps), 4)]
        s, fl = sim(y, hs)
        ni = v(s, "ni_class_1_employer", y)
        o = np.array([old(y, p["dob"], p["pay"], p["app"]) for p in fl])
        l = np.array([law(y, p["dob"], p["pay"], p["app"]) for p in fl])
        ch = np.abs(ni - o) > 0.004
        dm, dn = np.abs(o - l), np.abs(ni - l)
        wr = (dn - dm) * ch
        k = int(np.argmax(wr))
        k2 = int(np.argmax(np.where(ch, dn, 0)))
        lines.append(f"E {y} n={len(ni)} moved={ch.sum()} worse>.01={(wr>0.01).sum()} >.30={(wr>0.30).sum()} >1={(wr>1).sum()} worst={wr[k]:.2f} [{fl[k]['dob']} app{int(fl[k]['app'])} {fl[k]['pay']} main{o[k]:.2f} here{ni[k]:.2f} law{l[k]:.2f}] maxerr={dn[k2]:.2f} [{fl[k2]['dob']} app{int(fl[k2]['app'])} {fl[k2]['pay']} main{o[k2]:.2f} here{ni[k2]:.2f} law{l[k2]:.2f}] changedErrMain={dm[ch].sum():.0f} here={dn[ch].sum():.0f}")


def reforms(lines):
    R = {
        "rate16": {RATE: {"Y": 0.16}},
        "rate0": {RATE: {"Y": 0.0}},
        "rate-10": {RATE: {"Y": -0.10}},
        "st200": {C1 + "employer_scale[1].threshold": {"Y": 200}},
        "ust500": {C1 + "thresholds.upper_secondary_threshold": {"Y": 500}},
        "ustinf": {C1 + "thresholds.upper_secondary_threshold": {"Y": float("inf")}},
        "u21->23": {C1 + "secondary_zero_rate_age_limits.under_21_group": {"Y": 23}},
        "u21->0": {C1 + "secondary_zero_rate_age_limits.under_21_group": {"Y": 0}},
        "apprinf": {C1 + "secondary_zero_rate_age_limits.relevant_apprentice": {"Y": float("inf")}},
        "exemptpen": {"gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions": {"Y": "flip"}},
        "incid50": {RATE: {"Y": 0.18}, "gov.contrib.policyengine.employer_ni.employee_incidence": {"Y": 0.5}},
        "basicrate": {"gov.hmrc.income_tax.rates.uk[0].rate": {"Y": 0.25}},
    }
    for y in (2020, 2022, 2025, 2029):
        hs = homes(y, 110, y * 7)
        b, fl = sim(y, hs)
        nib, eib = v(b, "ni_class_1_employer", y), v(b, "employment_income", y)
        c = np.array([bool(crosses(y, p["dob"], p["app"])) for p in fl])
        kid = np.array([age_on(p["dob"], paydays(y)[-1]) < 16 for p in fl])
        flag = b.tax_benefit_system.parameters(f"{y}-06-01").gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions
        for name, r in R.items():
            r = {k: {str(y): ((not flag) if z == "flip" else z) for z in q.values()} for k, q in r.items()}
            try:
                s, _ = sim(y, hs, r)
                pay = v(s, "employment_income", y)
                ni = v(s, "ni_class_1_employer", y)
                bc, ac, ec = v(s, "baseline_employer_cost", y), v(s, "adjusted_employer_cost", y), v(s, "employer_cost", y)
                d = pay - eib
                has = (pay > 0) & (eib > 0)
                full = has & ~c
                ex = lambda q: f"{np.abs(q).max():.2f}" if len(q) else "-"
                lines.append(f"R {y} {name}: cross={c.sum()} dpay(cross)={d[c].sum():.2f} dpay(full,>=16)={d[~c & ~kid].sum():.2f} dpay(kids)={d[kid].sum():.2f} nmove={int((np.abs(d)>0.005).sum())} |adj-base|cross={ex((ac-bc)[has & c])} full={ex((ac-bc)[full])} |cost-base|cross={ex((ec-bc)[has & c])} full={ex((ec-bc)[full])} nan={int(np.isnan(pay).sum()+np.isnan(ni).sum())} crcfull={zlib.crc32(np.round(d[~c & ~kid],2).astype(np.float32).tobytes())}")
            except Exception as err:
                lines.append(f"R {y} {name}: {type(err).__name__} {str(err)[:200]}")


def odd(lines):
    def one(y, **k):
        s = Simulation(situation={"people": {"p": {a: {y: z} for a, z in k.items()}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}})
        return float(s.calculate("ni_class_1_employer", y)[0])
    for label, k in {
        "age20 whole": dict(age=20), "age21 whole": dict(age=21), "age15 whole 90k": dict(age=15, employment_income=90000), "age16 whole 90k": dict(age=16, employment_income=90000),
        "age20.5": dict(age=20.5), "age20.99": dict(age=20.99), "age20 msb 9": dict(age=20, months_since_last_birthday=9.0), "age21 msb 2": dict(age=21, months_since_last_birthday=2.0),
        "29Feb 2004": dict(age=21, date_of_birth=20040229), "age40 supplied not liable": dict(age=40, ni_class_1_secondary_liable=False), "age10 supplied liable": dict(age=10, ni_class_1_secondary_liable=True),
        "age15 turning 16 Nov, supplied False": dict(age=15, date_of_birth=20091106, employment_income=90000, ni_class_1_secondary_liable=False),
        "age15 turning 16 Nov": dict(age=15, date_of_birth=20091106, employment_income=90000),
        "ni income supplied": dict(age=20, date_of_birth=20041106, ni_class_1_income=30000), "age0": dict(age=0), "age110": dict(age=110),
    }.items():
        k = {"employment_income": 30000, **k}
        try:
            lines.append(f"O {label}: {one(2025, **k):.4f}")
        except Exception as err:
            lines.append(f"O {label}: {type(err).__name__} {str(err)[:160]}")
    s = Simulation(situation={"people": {"p": {"age": {2025: 20}, "date_of_birth": {2025: 20041106}, "employment_income": {2025: 30000}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}})
    for y in (2025, 2026, 2027):
        try:
            lines.append(f"O carry {y}: age={s.calculate('age', y)[0]} pay={s.calculate('employment_income', y)[0]:.2f} ni={s.calculate('ni_class_1_employer', y)[0]:.2f}")
        except Exception as err:
            lines.append(f"O carry {y}: {type(err).__name__} {str(err)[:160]}")


def table(parts):
    lines = []
    for f in parts:
        try:
            f(lines)
        except Exception:
            import traceback
            lines.append(f"{f.__name__} CRASH " + traceback.format_exc()[-900:].replace("\n", " / "))
    print("\n".join("ZZ " + x[i:i + 380] for x in lines for i in range(0, len(x), 380)))
    pytest.fail("table")


def test_one():
    table((general, edge, odd))


def test_two():
    table((reforms,))
