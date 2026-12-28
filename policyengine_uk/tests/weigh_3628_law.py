"""The law's amounts for the made-up homes, month by month. Not for merging."""

from fractions import Fraction
from math import ceil

import numpy as np

from policyengine_uk.tests.weigh_3628_homes import by_home, run

# months without the floor and with the increase; floor and increase;
# floor at 63%; floor at 55%
MIXES = {"5": (5, 1, 2, 4), "4": (4, 2, 2, 4), "6": (6, 0, 2, 4), "late": (5, 1, 1, 5)}
PARTS = ("eased_uplift", "floor_uplift", "floor_63", "floor_55")
SA = {
    2020: {"s0": 342.72, "s1": 409.89, "c0": 488.59, "c1": 594.04},
    2021: {"s0": 257.33, "s1": 324.84, "c0": 403.93, "c1": 509.91},
}
CHILD = {2020: (281.25, 235.83), 2021: (282.50, 237.08)}
EXTRA = [
    "scottish_child_payment",
    "best_start_early_learning_payment",
    "best_start_school_age_payment",
    "best_start_pregnancy_and_baby_payment",
    "best_start_foods",
    "northern_ireland_energy_payment",
    "targeted_childcare_entitlement",
    "tax_free_childcare",
]


def pence(x):
    return np.floor(np.round(x * 100, 6) + 0.5) / 100


def own_earned(p, year, scot):
    """Earnings less tax and National Insurance, for a check on the model."""
    pa, sp, lp = (12_500, 6_475, 9_500) if year == 2020 else (12_570, 6_515, 9_568)
    trade, pay = p.get("trade", 0), p.get("pay", 0)
    income = max(0, trade + pay - pa)
    if scot:
        a, b = (2_085, 12_658) if year == 2020 else (2_097, 12_726)
        tax = (
            0.19 * min(income, a)
            + 0.2 * max(0, min(income, b) - a)
            + 0.21 * max(0, income - b)
        )
    else:
        tax = 0.2 * income
    ni = 0.12 * max(0, pay - lp) + 0.09 * max(0, trade - lp)
    return trade + pay - tax - ni - (158.6 if trade >= sp else 0)


def own_maximum(h, year, housing):
    """Standard allowance without the 2021 increase, children and rent."""
    adults = [p for p in h["people"] if "hours" in p]
    key = ("c" if len(adults) > 1 else "s") + (
        "1" if max(a["age"] for a in adults) >= 25 else "0"
    )
    total = SA[year][key]
    months = sorted(
        (12 * p["age"] + p["months"] for p in h["people"] if "months" in p),
        reverse=True,
    )
    # born before 6 April 2017: this many months before 6 October of the year
    edge = 12 * (year - 2017) + 6
    for n, m in enumerate(months):
        if n == 0:
            total += CHILD[year][0] if m > edge else CHILD[year][1]
        elif n == 1 or m > edge:
            total += CHILD[year][1]
    return total + housing / 12


def month_award(h, year, part, base, actual, floored, benefit, housing):
    uplift = 86.67 if part.endswith("uplift") and year == 2021 else 0
    rate = 0.55 if part == "floor_55" else 0.63
    kids = any("months" in p for p in h["people"])
    allowance = 0
    if kids:
        allowance = {
            (2020, 1): 292,
            (2020, 0): 512,
            (2021, 1): 293,
            (2021, 0): 515,
        }[year, int(housing > 0)] + (42 if part == "floor_55" else 0)
    earned = (actual if part.startswith("eased") else floored) / 12
    if h["savings"] > 16_000:
        return 0.0
    tariff = 4.35 * ceil(max(0, h["savings"] - 6_000) / 250)
    award = max(0.0, base + uplift - rate * max(0, earned - allowance) - tariff)
    couple = sum("hours" in p for p in h["people"]) > 1
    london = h["region"] == "LONDON"
    if couple or kids:
        cap = 23_000 if london else 20_000
    else:
        cap = 15_410 if london else 13_400
    if actual / 12 < (604 if year == 2020 else 617):
        award -= max(0.0, award + benefit / 12 - cap / 12)
    return float(pence(max(0.0, award)))


def weeks(flags):
    total, k = 0, 0
    for f in list(flags) + [False]:
        if f:
            k += 1
        elif k:
            total += ceil(Fraction(52 * k, 12))
            k = 0
    return min(total, 52)


def by_adults(sim, name, year, homes, which):
    x = np.asarray(sim.calculate(name, year), dtype=float)
    out, i = np.zeros(len(homes)), 0
    for n, h in enumerate(homes):
        for p in h["people"]:
            if "hours" in p:
                out[n] += x[i]
            i += 1
    return out


def compare(homes, year, own=True):
    settings = ["main", "pr"] + (list(PARTS) if year == 2021 else [])
    names = [
        "universal_credit",
        "council_tax_benefit",
        "household_net_income",
        *EXTRA,
    ]
    v = {}
    for s in settings:
        sim = run(homes, year, s)
        v[s] = {k: by_home(sim, k, year) for k in names}
        if s == "main":
            facts = {
                "actual": by_adults(
                    sim, "uc_individual_earned_income_before_mif", year, homes, None
                ),
                "floored": by_adults(
                    sim, "uc_individual_earned_income", year, homes, None
                ),
                "benefit": by_home(sim, "child_benefit", year),
                "housing": by_home(sim, "uc_housing_costs_element", year),
                "maximum": by_home(sim, "uc_maximum_amount", year),
            }
        del sim
    f = facts
    n = len(homes)
    base = np.array([own_maximum(h, year, f["housing"][i]) for i, h in enumerate(homes)])
    earned = np.array(
        [
            sum(own_earned(p, year, h["region"] == "SCOTLAND") for p in h["people"] if "hours" in p)
            for h in homes
        ]
    )
    checks = {
        "earned": np.abs(earned - f["actual"]).max(),
        "maximum": np.abs(12 * base + (6 * 86.67 if year == 2021 else 0) - f["maximum"]).max(),
    }

    def awards(part):
        return np.array(
            [
                month_award(
                    h, year, part, base[i], f["actual"][i], f["floored"][i],
                    f["benefit"][i], f["housing"][i],
                )
                for i, h in enumerate(homes)
            ]
        )

    law = {}
    if year == 2020:
        one = awards("eased")
        checks["award"] = np.abs(12 * one - v["pr"]["universal_credit"]).max()
        law["5"] = {k: v["pr"][k].copy() for k in names}
        law["5"]["universal_credit"] = 12 * one
        if not own:
            one = pence(v["pr"]["universal_credit"] / 12)
            law["5"]["universal_credit"] = 12 * one
        law["5"]["household_net_income"] += 12 * one - v["pr"]["universal_credit"]
        months = {"5": np.repeat(one[:, None], 12, axis=1)}
    else:
        month = {p: awards(p) for p in PARTS}
        if not own:
            month = {p: pence(v[p]["universal_credit"] / 12) for p in PARTS}
        checks["award"] = max(
            np.abs(12 * month[p] - v[p]["universal_credit"]).max() for p in PARTS
        )
        months = {}
        for mix, w in MIXES.items():
            order = [p for p, k in zip(PARTS, w) for _ in range(k)]
            m = np.stack([month[p] for p in order], axis=1)
            months[mix] = m
            x = {
                k: sum(v[p][k] * c for p, c in zip(PARTS, w)) / 12 for k in names
            }
            rest = x["household_net_income"] - x["universal_credit"]
            extra_in = [
                k
                for k in EXTRA
                if k not in ("targeted_childcare_entitlement", "tax_free_childcare")
            ]
            for k in extra_in:
                rest = rest - x[k]
            on = m > 0.005
            # an application counts in the month after an award too
            may = on | np.concatenate([np.zeros((n, 1), bool), on[:, :-1]], axis=1)
            full = {k: v["eased_uplift"][k] for k in EXTRA}
            low = v["floor_55"]
            x["scottish_child_payment"] = np.array(
                [full["scottish_child_payment"][i] / 52 * weeks(on[i]) for i in range(n)]
            )
            x["northern_ireland_energy_payment"] = low["northern_ireland_energy_payment"]
            x["targeted_childcare_entitlement"] = full["targeted_childcare_entitlement"]
            x["best_start_school_age_payment"] = full[
                "best_start_school_age_payment"
            ] * may[:, 2:11].any(axis=1)
            early, baby, foods = np.zeros(n), np.zeros(n), np.zeros(n)
            limit = [610 if j < 4 else 625 for j in range(12)]
            for i, h in enumerate(homes):
                scot = h["region"] == "SCOTLAND"
                if not scot:
                    continue
                part_earned = [
                    (f["actual"][i] if p.startswith("eased") else f["floored"][i]) / 12
                    for p in order
                ]
                good = [on[i, j] and part_earned[j] <= limit[j] for j in range(12)]
                # the period itself, the next one, and eight weeks
                fed = [any(good[max(0, j - 2) : j + 1]) for j in range(12)]
                two = [
                    j
                    for p in h["people"]
                    if "months" in p
                    for j in [24 - 12 * p["age"] - p["months"] + 6]
                    if 0 <= j < 12
                ]
                early[i] = 252.5 * sum(may[i, j:].any() for j in two)
                born = [
                    6 - 12 * p["age"] - p["months"]
                    for p in h["people"]
                    if "months" in p and 0 <= 6 - 12 * p["age"] - p["months"]
                ]
                if born and full["best_start_pregnancy_and_baby_payment"][i]:
                    b = born[0]
                    if may[i, max(0, b - 3) : b + 7].any():
                        baby[i] = full["best_start_pregnancy_and_baby_payment"][i]
                for p in h["people"]:
                    if "months" not in p:
                        continue
                    for j in range(12):
                        old = 12 * p["age"] + p["months"] - 6 + j
                        if fed[j] and 0 <= old < 36:
                            rate = 4.25 if j < 4 else 4.5
                            foods[i] += rate * (2 if old < 12 else 1) * 52 / 12
            x["best_start_early_learning_payment"] = early
            x["best_start_pregnancy_and_baby_payment"] = baby
            x["best_start_foods"] = foods
            x["universal_credit"] = m.sum(axis=1)
            x["household_net_income"] = (
                rest + x["universal_credit"] + sum(x[k] for k in extra_in)
            )
            law[mix] = x
    moved = v["pr"]["household_net_income"] - v["main"]["household_net_income"]
    parts = sum(
        v["pr"][k] - v["main"][k]
        for k in names
        if k not in ("household_net_income", "targeted_childcare_entitlement")
    )
    checks["net_income_adds_up"] = np.abs(moved - parts).max()
    return v, law, months, f, checks


def tally(v, law, key, only=None):
    """nearer, further, unchanged, unsettled, with the largest of each."""
    a, b = v["main"][key], v["pr"][key]
    still = np.abs(b - a) < 0.01
    gain = {k: np.abs(a - x[key]) - np.abs(b - x[key]) for k, x in law.items()}
    g = gain["5"]
    side = {k: np.where(x > 0.01, 1, np.where(x < -0.01, -1, 0)) for k, x in gain.items()}
    s = side["5"]
    settled = np.ones(len(a), bool)
    for x in side.values():
        settled &= x == s
    settled &= s != 0
    keep = np.ones(len(a), bool) if only is None else only
    near, far = (~still & settled & (s > 0) & keep), (~still & settled & (s < 0) & keep)
    loose = ~still & ~settled & keep
    return dict(
        near=near, far=far, still=still & keep, loose=loose, gain=g,
        text=(
            f"nearer {near.sum()} by up to {g[near].max() if near.any() else 0:.2f}; "
            f"further {far.sum()} by up to {-g[far].min() if far.any() else 0:.2f}; "
            f"same {(still & keep).sum()}; unsettled {loose.sum()} up to "
            f"{np.abs(b - a)[loose].max() if loose.any() else 0:.2f} "
            f"[5m: +{(loose & (g > 0)).sum()} -{(loose & (g < 0)).sum()}]"
        ),
    )
