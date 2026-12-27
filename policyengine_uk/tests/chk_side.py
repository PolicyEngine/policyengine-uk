"""Runs with another checkout's package: its results, and each part of the year's. Throwaway."""
import json
import sys
from fractions import Fraction as F

import numpy as np

import policyengine_uk
from policyengine_uk import Simulation
from policyengine_uk.programs import budget_variables

from chk_draw import Y, homes, situation

job = json.loads(sys.argv[1])
drawn = homes(job["count"], job["seed"], job.get("mode", "any"))
if job.get("only") is not None:
    drawn = [drawn[i] for i in job["only"]]
if job.get("custom"):
    drawn = [tuple(h) for h in job["custom"]]
reform = job.get("reform")
kw = {"reform": reform} if reform else {}
names = [n for _, u, _ in drawn for n in u]
VARS = [*dict.fromkeys([*budget_variables("benefit"), *budget_variables("tax")]), "household_market_income", "pension_contributions", "household_net_income"]
UNIT = ["best_start_pregnancy_and_baby_payment", "northern_ireland_energy_payment", "universal_credit", "council_tax_benefit"]
PERS = ["scottish_child_payment", "best_start_foods", "best_start_early_learning_payment", "targeted_childcare_entitlement", "extended_childcare_entitlement", "universal_childcare_entitlement"]
out = {}


def tables(sim, label):
    for v in VARS:
        out[f"{label}|{v}"] = np.asarray(sim.calculate(v, Y, map_to="household"), float)
    for v in UNIT + PERS:
        out[f"{label}|U|{v}"] = np.asarray(sim.calculate(v, Y), float)


def with_inputs(**arrays):
    extra = {n: {v: a[i].item() for v, a in arrays.items()} for i, n in enumerate(names)}
    return Simulation(situation=situation(drawn, extra=extra), **kw)


base = Simulation(situation=situation(drawn), **kw)
of = lambda v, m=None: np.asarray(base.calculate(v, Y, **({"map_to": m} if m else {})))
tables(base, "main")
unit = base.populations["benunit"]
out["member_of"] = mo = np.asarray(unit.members_entity_id)
out["home_of_person"] = hp = np.asarray(base.populations["household"].members_entity_id)
hu = np.zeros(len(names), int); hu[mo] = hp
out["home_of_unit"] = hu
for v in ("age", "months_since_last_birthday"):
    out[v] = of(v).astype(float)
half = lambda x: int((x + F(1, 2)) // 1)


def penny(pounds):
    """A twelfth of a year's amount in whole pence, half a penny up."""
    return half(F(round(float(pounds) * 100)) / 12)


kind = of("uc_standard_allowance_claimant_type").astype(str)
SA = {"SINGLE_YOUNG": (34272, 25733), "SINGLE_OLD": (40989, 32484), "COUPLE_YOUNG": (48859, 40393), "COUPLE_OLD": (59404, 50991)}
elig = of("is_uc_eligible") & of("claims_universal_credit")
housing = of("uc_housing_costs_element"); ndd = of("uc_non_dep_deductions"); care = of("uc_childcare_element")
child = of("uc_individual_child_element"); dis = of("uc_individual_disabled_child_element"); sev = of("uc_individual_severely_disabled_child_element")
lcwra = of("uc_LCWRA_element"); lcwra = lcwra if len(lcwra) == len(names) else np.bincount(mo, lcwra, minlength=len(names))
carer = of("uc_carer_element"); earned = of("uc_earned_income_before_work_allowance"); unearned = of("uc_unearned_income")
allowed = of("is_uc_work_allowance_eligible")
full = of("uc_maximum_amount")
awards, off = [], []
for u in range(len(names)):
    if not elig[u]:
        awards.append([(0, 0)] * 4); continue
    old, new = SA[kind[u]]
    members = np.flatnonzero(mo == u)
    nk = sum(child[m] > 0 for m in members)
    kids = sum(penny(child[m]) for m in members)
    ds = sum(penny(dis[m]) for m in members); ss = sum(penny(sev[m]) for m in members)
    nd, ns = sum(dis[m] > 0 for m in members), sum(sev[m] > 0 for m in members)
    rest = kids + ds + ss + penny(lcwra[u]) + penny(carer[u]) + penny(housing[u]) + penny(care[u])
    n_carer = round(carer[u] / 12 / 163.73); n_ndd = round(ndd[u] / 12 / 75.53) if housing[u] > 0 else 0
    if job.get("reform_rates"):
        april = 0
    else:
        april = 125 * nk + 64 * nd + 212 * ns + 171 * (lcwra[u] > 0) + 81 * n_carer - 38 * n_ndd
    e, un = penny(earned[u]), penny(unearned[u])
    row = []
    for sa, (lo, hi), taper, less in ((old, (29200, 51200), 63, april), (new + 8667, (29300, 51500), 63, 0), (new, (29300, 51500), 63, 0), (new, (33500, 55700), 55, 0)):
        most = sa + rest - less
        over = max(e - (allowed[u] * (lo if housing[u] > 0 else hi)), 0)
        row.append((most, max(most - half(F(int(over) * taper, 100)) - un, 0)))
    awards.append(row)
    off.append(abs((new * 12 + 52002 + rest * 12) / 100 - full[u]))
out["full_off"] = np.array([max(off or [0])])
awards = np.array(awards, float).reshape(len(names), 4, 2)
out["awards"] = awards
out["main_award"] = of("universal_credit_pre_benefit_cap")
T = np.bincount(mo, of("tax_free_childcare_without_universal_credit"), minlength=len(names))
legacy = sum(np.bincount(mo, of(v), minlength=len(names)) for v in ("child_tax_credit_reported", "working_tax_credit_reported", "housing_benefit_reported", "income_support_reported", "esa_income_reported")) > 0
out["T"], out["legacy"] = T, legacy
out["main_forgoes"] = of("forgoes_universal_credit_for_tax_free_childcare")
chooser = (T > 0) | (awards[:, :, 1].max(axis=1) > 0)
out["chooser"] = chooser
no = np.zeros(len(names), bool)
moving = {}
for k in range(4):
    most, left = awards[:, k, 0] * 0.12, awards[:, k, 1] * 0.12
    taken = np.where(left > 0, most - left, most)
    for label, f in (("claim", no), ("none", chooser)):
        s = with_inputs(uc_maximum_amount=most, uc_income_reduction=taken, forgoes_universal_credit_for_tax_free_childcare=f)
        tables(s, f"{label}{k}")
        if job.get("scan") and label == "claim":
            for v, var in s.tax_benefit_system.variables.items():
                if str(var.definition_period) != "year" or var.value_type not in (int, float, bool):
                    continue
                try:
                    moving.setdefault(v, []).append(np.asarray(s.calculate(v, Y)).astype(float))
                except Exception:
                    pass
if job.get("scan"):
    print("SCAN " + " ".join(sorted(v for v, a in moving.items() if len(a) == 4 and any(np.nanmax(np.abs(x - a[0])) > 0.02 for x in a))))
out["origin"] = np.array([policyengine_uk.__file__])
np.savez(job["out"], **out)
