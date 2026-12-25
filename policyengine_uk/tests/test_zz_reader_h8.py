"""Throwaway reader's comparison of student loan interest rates. Not for merging."""

import hashlib
from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation

IR = "gov.hmrc.student_loans.interest_rates"
PARTS = (
    "taxable_employment_income",
    "taxable_pension_income",
    "taxable_self_employment_income",
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
)
# RPI to March, by the September it starts (ONS CZBH); caps by month (GOV.UK).
RPI = {2014: "2.5", 2015: "0.9", 2016: "1.6", 2017: "3.1", 2018: "3.3", 2019: "2.4", 2020: "2.6"}
RPI |= {2021: "1.5", 2022: "9", 2023: "13.5", 2024: "4.3", 2025: "3.2", 2026: "4.1"}
CAPS = {(2021, 7): "5.3", (2021, 8): "5.3", (2021, 9): "4.2", (2021, 10): "4.1", (2021, 11): "4.1", (2021, 12): "4.1"}
CAPS |= {(2022, 1): "4.4", (2022, 2): "4.4", (2022, 9): "6.3", (2022, 10): "6.3", (2022, 11): "6.3", (2022, 12): "6.5"}
CAPS |= {(2023, 1): "6.5", (2023, 2): "6.5", (2023, 3): "6.9", (2023, 4): "6.9", (2023, 5): "6.9", (2023, 6): "7.1"}
CAPS |= {(2023, 7): "7.1", (2023, 8): "7.1", (2023, 9): "7.3", (2023, 10): "7.3", (2023, 11): "7.3", (2023, 12): "7.5"}
CAPS |= {(2024, 1): "7.6", (2024, 2): "7.6", (2024, 3): "7.7", (2024, 4): "7.8", (2024, 5): "7.8", (2024, 6): "7.9"}
CAPS |= {(2024, 7): "7.9", (2024, 8): "8"}
LAW_H = {2015: 41000, 2016: 41000, 2017: 41000, 2018: 45000, 2019: 46305, 2020: 47835, 2021: 49130, 2022: 49130}
LAW_H |= {2023: 49130, 2024: 49130, 2025: 51245, 2026: 52885, 2027: 52885, 2028: 52885, 2029: 52885}


def law_rate(kind, year, pence, low, high, rpi, add=F(3, 100)):
    """Mean of twelve monthly rates, in exact fractions. rpi: September -> Fraction."""
    pence, low, high = F(pence), F(low) * 100, F(high) * 100
    share = min(max((pence - low) / (high - low), 0), 1)
    extra = {"P2": add * share, "PG": F(3, 100), "P5": F(0)}[kind]
    covered = {"P2": pence > low, "PG": True, "P5": False}[kind]
    total = F(0)
    for y, m in [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in (1, 2, 3)]:
        sept = y if m >= 9 else y - 1
        r = max(rpi[sept], 0) + extra
        if covered and (2026, 9) <= (y, m) <= (2027, 8):
            r = min(r, F(6, 100))
        cap = CAPS.get((y, m))
        if cap is not None:
            cap = F(cap) / 100
            if r - cap >= (F(1, 1000) if (y, m) >= (2023, 12) else 0) and r > cap:
                r = cap
        total += r
    return float(total / 12)


def sim_of(year, incomes, reform=None, plan="PLAN_2"):
    people = {
        str(i): {"age": {year: 30}, "student_loan_plan": {year: plan}, **{k: {year: v} for k, v in x.items()}}
        for i, x in enumerate(incomes)
    }
    groups = {n: {"members": [n]} for n in people}
    return Simulation(situation={"people": people, "benunits": groups, "households": groups}, reform=reform)


def params(sim, year):
    g = sim.tax_benefit_system.parameters.gov
    p = sim.tax_benefit_system.parameters(year).gov
    s = p.hmrc.student_loans
    rpi = {k: F(v) / 100 for k, v in RPI.items()}
    for y in range(2027, 2034):
        rpi[y] = F(str(round(float(g.economic_assumptions.yoy_growth.obr.rpi(f"{y}-01-01")), 12)))
    main = float(p.economic_assumptions.yoy_growth.obr.rpi)
    return float(s.thresholds.plan_2), float(s.interest_rates.plan_2.upper_threshold), rpi, main, float(p.boe.base_rate)


def main_rate(main, pounds, low, high, add=0.03):
    return main + add * np.clip((np.asarray(pounds) - low) / (high - low), 0, 1)


def show(records):
    lines = [""]
    for r in records:
        r = " ".join(r.split())
        if len(lines[-1]) + len(r) > 385:
            lines.append("")
        lines[-1] += r + " # "
    pytest.fail("\n".join(lines), pytrace=False)


def test_g_published_tests():
    """Run the change's own Python tests apart, so many failures don't stop this file."""
    import subprocess
    import sys

    f = "policyengine_uk/tests/test_student_loan_interest_published.py"
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", "-rA", "--tb=no", f], capture_output=True, text=True)
    rows = [x for x in r.stdout.splitlines() if x.startswith(("PASSED", "FAILED", "ERROR"))]
    count = {}
    for x in rows:
        k = x.split()[0] + " " + x.split("::")[1].split("[")[0].split(" ")[0]
        count[k] = count.get(k, 0) + 1
    show(["G " + r.stdout.strip().splitlines()[-1]] + [f"{k} x{v}" for k, v in count.items()])


def split(rng, total, count):
    if count == 1 or total <= count:
        return [total]
    cuts = sorted(rng.choice(total - 1, count - 1, replace=False) + 1)
    return [int(x) for x in np.diff([0, *cuts, total])]


def is_branch(sim):
    return hasattr(sim.tax_benefit_system.parameters.gov.hmrc.student_loans.interest_rates, "rpi_to_march")


def line(tag, got, want, old, low, high):
    got, want, old = map(np.asarray, (got, want, old))
    e = np.abs(got - want)
    o = np.abs(got - old)
    return (
        f"{tag} n={len(got)} L={low:.0f} H={high:.0f} offlaw={int((e > 6e-9).sum())} max={e.max():.1e} "
        f"offmain={int((o > 6e-9).sum())} max={o.max():.1e}"
    )


def test_a_split_incomes_at_both_thresholds():
    out, rng = [], np.random.default_rng(81)
    for year in range(2015, 2033):
        low, high, rpi, main, _ = params(sim_of(year, [{}]), year)
        targets = [0, 1] + [int(round(x * 100)) + d for x in (low, high) for d in (-1, 0, 1)]
        targets += [int(x) for x in rng.integers(100, int(high * 130), 12)]
        incomes, pence = [], []
        for t in targets:
            for count in range(1, 8):
                for _ in range(3):
                    names = rng.permutation(PARTS)[:count]
                    incomes.append({n: v / 100 for n, v in zip(names, split(rng, t, count))})
                    pence.append(t)
        sim = sim_of(year, incomes)
        got = sim.calculate("plan_2_interest_rate", year)
        want = [law_rate("P2", year, t, low, high, rpi) for t in pence]
        out.append(line(f"A {year}", got, want, main_rate(main, np.array(pence) / 100, low, high), low, high))
    show(out)


REFORMS = [
    (2026, {f"{IR}.rpi_to_march": {"2026": 0.07}}, {2025: F(7, 100), 2026: F(7, 100)}, None),
    (2024, {f"{IR}.rpi_to_march": {"2024": 0.064}}, {2023: F(64, 1000), 2024: F(64, 1000)}, None),
    (2024, {f"{IR}.rpi_to_march": {"2024": 0.0775}}, {2023: F(775, 10000), 2024: F(775, 10000)}, None),
    (2023, {f"{IR}.rpi_to_march": {"2023": 0.05}}, {2022: F(5, 100), 2023: F(5, 100)}, None),
    (2026, {f"{IR}.rpi_to_march": {"2026": 0.07}, "gov.hmrc.student_loans.thresholds.plan_2": {"2026": 30000.55}}, {2025: F(7, 100), 2026: F(7, 100)}, F("30000.55")),
    (2026, {f"{IR}.rpi_to_march": {"2026": 0.07}, f"{IR}.plan_2.additional_rate": {"2026": 0}}, {2025: F(7, 100), 2026: F(7, 100)}, 0),
]


def test_b_reforms_at_limits():
    out, rng = [], np.random.default_rng(82)
    for n, (year, reform, rpis, special) in enumerate(REFORMS):
        try:
            sim0 = sim_of(year, [{}], reform)
            low, high, rpi, main, _ = params(sim0, year)
        except Exception as e:
            out.append(f"B{n} {year} not on this commit: {type(e).__name__}")
            continue
        rpi |= rpis
        add = F(0) if special == 0 and special is not None else F(3, 100)
        lowf = special if special else F(str(low))
        limits = [int(round(low * 100)), int(round(high * 100))]
        if n in (1, 2, 3):
            r = rpis[year]
            for cap, trig in ((F(78, 1000), F(1, 1000)), (F(79, 1000), F(1, 1000)), (F(80, 1000), F(1, 1000)), (F(73, 1000), F(0)), (F(75, 1000), F(1, 1000))):
                need = (cap + trig - r) / F(3, 100)
                if 0 < need < 1:
                    limits.append(int((lowf + need * (F(str(high)) - lowf)) * 100))
        incomes, pence = [], []
        for t in limits:
            for d in (-2, -1, 0, 1, 2):
                for count in range(1, 8):
                    for _ in range(6):
                        incomes.append({k: v / 100 for k, v in zip(rng.permutation(PARTS)[:count], split(rng, t + d, count))})
                        pence.append(t + d)
        got = sim_of(year, incomes, reform).calculate("plan_2_interest_rate", year)
        want = [law_rate("P2", year, t, lowf, F(str(high)), rpi, add) for t in pence]
        out.append(line(f"B{n} {year} limits={limits}", got, want, got, low, high))
    show(out)


def test_c_reliefs_and_supplied_totals():
    """Raw inputs with reliefs, and each supplied total, against hand sums in pence."""
    out, rng = [], np.random.default_rng(83)
    for year, rpi_v in ((2025, None), (2026, 0.07), (2024, 0.064)):
        reform = None if rpi_v is None else {f"{IR}.rpi_to_march": {str(year): rpi_v}}
        try:
            low, high, rpi, main, _ = params(sim_of(year, [{}], reform), year)
        except Exception as e:
            out.append(f"C {year} reform not on this commit: {type(e).__name__}")
            continue
        if rpi_v:
            rpi |= {year - 1: F(str(rpi_v)), year: F(str(rpi_v))}
        T = [int(round(x * 100)) + d for x in (low, high) for d in (-1, 0, 1)] * 25
        T += [int(x) for x in rng.integers(50_000, 7_000_000, 60)]
        c = lambda lo, hi: int(rng.integers(lo, hi))
        kinds = {}

        def add(kind, x, t):
            kinds.setdefault(kind, ([], []))
            kinds[kind][0].append({k: v / 100 for k, v in x.items()})
            kinds[kind][1].append(max(t, 0))

        for t in T:
            a = split(rng, t, 4)
            a += [0] * (4 - len(a))
            raw = dict(employment_income=a[0], private_pension_income=a[1], savings_interest_income=a[2], dividend_income=a[3])
            add("raw four incomes", raw, t)
            add("raw + gift aid", raw | dict(gift_aid=c(1, 300_000)), t)
            add("raw + own pension", raw | dict(personal_pension_contributions=c(1, 300_000)), t)
            g = c(0, a[0] + 1)
            add("payroll giving", raw | dict(payroll_giving=g), t)
            add("benefits in kind", raw | dict(benefits_in_kind=c(1, 900_000)), t)
            b = c(1, 900_000)
            add("BIK+giving", raw | dict(benefits_in_kind=b, payroll_giving=c(0, a[0] + 1)), t)
            loss = c(1, 1_000_000)
            add("trade loss relief", raw | dict(employment_income=a[0] + loss, trade_loss_relief_against_general_income=loss), t)
            add("supplied net income", dict(net_income=t, employment_income=c(1, 9_000_000)), t)
            ga, pr = c(1, 100_000), c(1, 100_000)
            add("supplied ANI+reliefs", dict(adjusted_net_income=t - ga - pr, gift_aid_grossed_up=ga, pension_contributions_relief=pr, employment_income=c(1, 9_000_000)), t if t - ga - pr != 0 else t)
            add("supplied both", dict(net_income=t, adjusted_net_income=c(1, 9_000_000)), t)
            add("supplied pre-loss", dict(net_income_before_trade_loss_relief=t + loss, trade_loss_relief_against_general_income=loss), t)
            s = c(-2_000_000, 0)
            add("negative trade", raw | dict(self_employment_income=s), t)
            add("negative savings", dict(employment_income=t, savings_interest_income=0, property_income=s), t)
        for kind, (xs, ts) in kinds.items():
            sim = sim_of(year, xs, reform)
            got = np.asarray(sim.calculate("plan_2_interest_rate", year))
            want = np.array([law_rate("P2", year, t, low, high, rpi) for t in ts])
            from policyengine_uk.utils.student_loans import student_loan_income

            pop = sim.populations["person"]
            from policyengine_core.periods import period as per

            old = np.asarray(student_loan_income(pop, per(year)), dtype=float)
            t = np.array(ts) / 100
            txt = f"C {year} {kind}: n={len(ts)} repay-inc off max={np.abs(old - t).max():.4f}"
            try:
                from policyengine_uk.utils.student_loan_interest import plan_2_interest_income

                new = np.asarray(plan_2_interest_income(pop, per(year), sim.tax_benefit_system.parameters))
                j = int(np.abs(new - t).argmax())
                txt += f" int-inc off>.001: {int((np.abs(new - t) > 1e-3).sum())} max={abs(new - t)[j]:.4f}"
                txt += f" rate off law {int((np.abs(got - want) > 6e-9).sum())} max={np.abs(got - want).max():.1e}"
                if abs(new - t)[j] > 1e-3:
                    txt += f" eg {xs[j]} new={new[j]:.2f} hand={t[j]:.2f} old={old[j]:.2f}"
            except ImportError:
                txt += f" rate off main formula max={np.abs(got - main_rate(main, t, low, high)).max():.1e}"
            out.append(txt[:390])
    show(out)


KEEP = ["student_loan_repayment", "student_loan_repayments", "student_loan_balance", "net_income", "adjusted_net_income", "income_tax", "national_insurance", "universal_credit", "household_net_income", "hbai_household_net_income"]
PLANS = ["NONE", "PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST"]


def test_d_drawn_households():
    out, rng = [], np.random.default_rng(84)
    for reform_name, reform in (("baseline", None), ("reform", {"gov.hmrc.student_loans.thresholds.plan_2": {"2015-01-01.2040-12-31": 24_000}, "gov.hmrc.student_loans.repayment_rate": {"2015-01-01.2040-12-31": 0.1}})):
        for year in ([2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2029, 2031] if reform is None else [2019, 2024, 2026, 2028]):
            people, bens, houses = {}, {}, {}
            for h in range(250):
                members = []
                for b in range(1 + (rng.random() < 0.25)):
                    bm = []
                    for a in range(1 + (rng.random() < 0.5)):
                        n = f"h{h}b{b}a{a}"
                        inc = lambda p, hi: round(float(rng.random() < p) * float(rng.uniform(0, hi)), 2)
                        people[n] = {
                            "age": {year: int(rng.integers(19, 75))},
                            "student_loan_plan": {year: str(rng.choice(PLANS))},
                            "employment_income": {year: inc(0.8, 90_000)},
                            "self_employment_income": {year: round(float(rng.random() < 0.3) * float(rng.uniform(-8_000, 40_000)), 2)},
                            "private_pension_income": {year: inc(0.2, 20_000)},
                            "savings_interest_income": {year: inc(0.3, 5_000)},
                            "dividend_income": {year: inc(0.2, 9_000)},
                            "property_income": {year: inc(0.2, 12_000)},
                            "gift_aid": {year: inc(0.2, 2_000)},
                            "personal_pension_contributions": {year: inc(0.2, 4_000)},
                            "student_loan_balance": {year: inc(0.7, 60_000)},
                        }
                        bm.append(n)
                    for k in range(int(rng.integers(0, 3))):
                        people[f"h{h}b{b}c{k}"] = {"age": {year: int(rng.integers(0, 16))}}
                        bm.append(f"h{h}b{b}c{k}")
                    bens[f"h{h}b{b}"] = {"members": bm}
                    members += bm
                houses[f"h{h}"] = {"members": members, "region": {year: REGIONS[h % 6]}, "rent": {year: float(rng.integers(0, 12_000))}, "tenure_type": {year: "RENT_PRIVATELY"}}
            sim = Simulation(situation={"people": people, "benunits": bens, "households": houses}, reform=reform)
            rate = np.asarray(sim.calculate("student_loan_interest_rate", year), dtype=float)
            digest = []
            for v in KEEP:
                x = np.asarray(sim.calculate(v, year))
                digest.append(hashlib.sha256(x.tobytes()).hexdigest()[:6])
            plan = np.asarray(sim.calculate("student_loan_plan", year)).astype(str)
            low, high, rpi, main, base = params(sim, year)
            from policyengine_uk.utils.student_loans import student_loan_income
            from policyengine_core.periods import period as per

            inc = np.asarray(student_loan_income(sim.populations["person"], per(year)), dtype=float)
            bits = []
            for p in PLANS:
                m = plan == p
                if p == "NONE":
                    bits.append(f"NONE{m.sum()}:{rate[m].max():.0f}")
                    continue
                old = {"PLAN_1": min(main, base + 0.01), "PLAN_4": min(main, base + 0.01), "PLAN_5": main, "POSTGRADUATE": main + 0.03}.get(p)
                old = main_rate(main, inc[m], low, high) if old is None else np.full(m.sum(), old)
                d = (rate[m] - old) * 100
                law = ""
                if p in ("PLAN_2", "PLAN_5", "POSTGRADUATE"):
                    kd = {"PLAN_2": "P2", "PLAN_5": "P5", "POSTGRADUATE": "PG"}[p]
                    w = np.array([law_rate(kd, year, int(round(i * 100)), low, high, rpi) for i in inc[m]])
                    law = f" law{np.abs(rate[m] - w).max():.0e}"
                bits.append(f"{p[-4:]} {m.sum()} up{(d > 1e-6).sum()} dn{(d < -1e-6).sum()} [{d.min():+.2f},{d.max():+.2f}]{law}")
            out.append(f"D {reform_name[:4]} {year} {'.'.join(digest)}")
            out.append("   " + " | ".join(bits))
    show(out)


def test_e_upper_threshold_defect():
    out = []
    for year in range(2015, 2030):
        low, high, rpi, main, base = params(sim_of(year, [{}]), year)
        lawh = LAW_H[year]
        pay = np.unique(np.r_[np.arange(int(low), 54_001, 25), low, high, lawh, lawh - 1, high - 1]).astype(float)
        got = np.asarray(sim_of(year, [{"employment_income": float(x)} for x in pay]).calculate("plan_2_interest_rate", year), dtype=float)
        err_main = main_rate(main, pay, low, high) - main_rate(main, pay, low, lawh)
        err_new = got - np.array([law_rate("P2", year, int(x * 100), low, lawh, rpi) for x in pay])
        i, j = np.abs(err_main).argmax(), np.abs(err_new).argmax()
        worse = (np.abs(err_new) > np.abs(err_main) + 1e-8).sum()
        out.append(
            f"E {year} L={low:.0f} H={high:.0f} lawH={lawh} main {err_main[i] * 100:+.3f}pt at {pay[i]:.0f}; "
            f"here {err_new[j] * 100:+.3f}pt at {pay[j]:.0f}; bigger {worse} of {len(pay)}"
        )
    show(out)


PLAN_1 = {2015: [1.5] * 5 + [0.9] * 7, 2016: [0.9] * 5 + [1.25] * 7, 2017: [1.25] * 8 + [1.5] * 4, 2018: [1.5] * 5 + [1.75] * 7, 2019: [1.75] * 12}
PLAN_1 |= {2020: [1.75] + [1.1] * 11, 2021: [1.1] * 10 + [1.25, 1.5], 2022: [1.5] * 5 + [2.75, 2.75, 3.25, 4, 4, 4.5, 5]}
PLAN_1 |= {2023: [5, 5.25, 5.25, 5.5, 6] + [6.25] * 7, 2024: [6.25] * 5 + [4.3] * 7, 2025: [4.3] * 5 + [3.2] * 7}


def test_f_table_and_reform_routes():
    from policyengine_core.reforms import Reform

    out = []
    for year in range(2015, 2032):
        sim = sim_of(year, [{}, {"employment_income": 100_000}])
        r = lambda v: [round(float(x) * 100, 3) for x in sim.calculate(v, year)]
        p2, p1, p4, p5, pg = (r(f"{v}_interest_rate") for v in ("plan_2", "plan_1", "plan_4", "plan_5", "postgraduate"))
        pub = f"{sum(PLAN_1[year]) / 12:.3f}" if year in PLAN_1 else "-"
        out.append(f"F {year} P2 {p2[0]} to {p2[1]} P1 {p1[0]} P4 {p4[0]} (published {pub}) P5 {p5[0]} PG {pg[0]}")
    sit = {"people": {"a": {"age": {y: 30 for y in range(2025, 2030)}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}
    routes = {
        "bare 2027 dict": lambda p, v: v and dict(reform={p: {"2027": v}}),
        "from_dict bare": lambda p, v: dict(reform=Reform.from_dict({p: {"2027": v}}, country_id="uk")),
        "explicit dict": lambda p, v: dict(reform={p: {"2027-09-01.2028-08-31": v}}),
        "explicit from_dict": lambda p, v: dict(reform=Reform.from_dict({p: {"2027-09-01.2028-08-31": v}}, country_id="uk")),
    }
    for path in (f"{IR}.rpi_to_march", "gov.economic_assumptions.yoy_growth.obr.rpi", "gov.boe.base_rate"):
        var = "plan_1_interest_rate" if "boe" in path else "plan_5_interest_rate"
        val = 0.01 if "boe" in path else 0.05
        for name, f in routes.items():
            try:
                s = Simulation(situation=sit, **f(path, val))
                out.append(f"F {path[-22:]} {name}: {var} " + " ".join(f"{y}:{float(s.calculate(var, y)[0]) * 100:.4f}" for y in range(2025, 2030)))
            except Exception as e:
                out.append(f"F {path[-22:]} {name}: {type(e).__name__}")
    show(out)
