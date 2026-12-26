"""Throwaway: made-up households, the formula before and after, and the law."""
import hashlib
import json
import warnings
import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.model_api import *

NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
C = "tax_credits_statutory_parental_pay"
M, P = "statutory_maternity_pay", "statutory_paternity_pay"
RATE = {2014: 138.18, 2015: 139.58, 2016: 139.58, 2017: 140.98, 2018: 145.18, 2019: 148.68, 2020: 151.20, 2021: 151.97, 2022: 156.66, 2023: 172.48, 2024: 184.03, 2025: 187.18, 2026: 194.32}
HOMES = 9
from policyengine_uk.utils.supplied_inputs import READS_EARLIER_INPUTS
REPAIRED = "statutory_maternity_pay_weeks" in READS_EARLIER_INPUTS


class tax_credits_statutory_parental_pay(Variable):
    value_type = float
    entity = Person
    label = "old"
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.tax_credits.means_test.statutory_parental_pay
        counted = 0
        for payment, most_weeks in [
            ("statutory_maternity_pay", p.maximum_weeks.maternity),
            ("statutory_paternity_pay", p.maximum_weeks.paternity),
        ]:
            pay = max_(person(payment, period), 0)
            given = person(f"{payment}_weeks", period)
            estimated = min_(pay / max_(p.weekly_rate, 0.01), most_weeks)
            weeks = where(given >= 0, given, estimated)
            counted += max_(pay - weeks * p.weekly_disregard, 0)
        return counted


class Old(Reform):
    def apply(self):
        self.update_variable(tax_credits_statutory_parental_pay)


def leave(r, year, payment):
    """A real leave: the pay of each week that falls in the year."""
    rate = RATE[min(year, 2026)]
    kind = r.choice(["low", "flat", "high"], p=[.35, .35, .3])
    n = int(r.integers(1, 3)) if payment == P else int(r.choice([39, r.integers(1, 39)]))
    weekly = round(float(r.uniform(.6 * rate + 25, rate)), 2) if kind == "low" else rate
    weeks = [weekly] * n
    if kind == "high" and payment == M:
        weeks[:6] = [round(float(r.uniform(rate, 700)), 2)] * min(n, 6)
    return kind, weeks


def draw(year, group, seed):
    r = np.random.default_rng([year, seed, sum(map(ord, group[0]))])
    people, units, homes, truth, tagsof = {}, {}, {}, {}, {}
    for h in range(HOMES * len(group)):
        pattern = group[h // HOMES]
        home, nation = [], NATIONS[(h + year) % 4]
        for f in range(2 if r.random() < 0.35 else 1):
            kind = str(r.choice(["single", "couple", "lone", "couple_kids", "pensioner"], p=[.05, .1, .35, .4, .1]))
            if f == 1 and r.random() < 0.5:
                kind = "grown"
            members, u, tags = [], {}, [kind]
            for a in range(2 if kind.startswith("couple") else 1):
                p = {}
                age = {"pensioner": r.integers(67, 85), "grown": r.integers(18, 25)}.get(kind, r.integers(20, 45))
                p["age"] = {year: int(age)}
                def put(k, v): p[k] = {year: v}
                name = f"h{h}f{f}a{a}"
                if kind == "pensioner":
                    put("state_pension", float(r.integers(2000, 11000))); put("private_pension_income", float(r.integers(0, 12000)))
                else:
                    if r.random() < 0.75:
                        put("employment_income", round(float(r.uniform(2000, 35000)), 2)); put("hours_worked", float(r.choice([10, 16, 24, 30, 40])) * 52)
                    if r.random() < 0.15:
                        put("self_employment_income", round(float(r.uniform(1000, 25000)), 2)); tags.append("self")
                    if r.random() < 0.1:
                        put("trading_loss", round(float(r.uniform(500, 9000)), 2)); tags.append("loss")
                    if r.random() < 0.1:
                        put("statutory_sick_pay", round(float(r.uniform(100, 3000)), 2)); tags.append("sick")
                    on = (a == 1 or kind in ("lone", "single", "grown")) and r.random() < 0.75
                    payment = M if on else (P if a == 0 and kind == "couple_kids" and r.random() < 0.4 else None)
                    if payment:
                        first, then = leave(r, year - 1, payment), leave(r, year, payment)
                        two, weeks = {year - 1: round(sum(first[1]), 2), year: round(sum(then[1]), 2)}, {year - 1: len(first[1]), year: len(then[1])}
                        W = f"{payment}_weeks"
                        carried = pattern in ("carried", "neighbour")
                        if pattern == "late": p[payment] = {year: two[year]}
                        elif carried: p[payment] = {year - 1: two[year - 1]}
                        else: p[payment] = two
                        if pattern == "both": p[W] = weeks
                        elif pattern != "none": p[W] = {year - 1: weeks[year - 1]}
                        if pattern == "neighbour" and h < 5: p[W][year] = weeks[year - 1]
                        truth[name] = (payment, first if carried else then, pattern)
                        tags.append(payment[10:13])
                if r.random() < 0.25:
                    put("savings_interest_income", round(float(r.uniform(50, 2500)), 2)); tags.append("savings")
                people[name] = p; members.append(name)
            kids = int(r.integers(1, 4)) if kind in ("lone", "couple_kids") else 0
            for c in range(kids):
                name = f"h{h}f{f}c{c}"
                people[name] = {"age": {year: int(r.integers(0, 14))}, "childcare_expenses": {year: float(r.choice([0, 0, 1500, 5000]))}}
                members.append(name)
            if kind != "grown" and r.random() < 0.85:
                if kids: people[members[0]]["child_tax_credit_reported"] = {year: 1000.0}
                if r.random() < 0.7: people[members[0]]["working_tax_credit_reported"] = {year: 1000.0}
                u = {"would_claim_CTC": {year: True}, "would_claim_WTC": {year: True}, "would_claim_uc": {year: False}}
                if r.random() < 0.5: people[members[0]]["housing_benefit_reported"] = {year: 1000.0}
            units[f"h{h}f{f}"] = {"members": members, **u}
            home += members
            for m in members: tagsof[m] = tags + [nation]
        homes[f"h{h}"] = {"members": home, "country": {year: nation}, "rent": {year: float(r.choice([0, 6000, 9000]))}, "savings": {year: float(r.choice([0, 0, 7000, 20000]))}, "council_tax": {year: 1500.0}, "tenure_type": {year: str(r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"]))}}
    return {"people": people, "benunits": units, "households": homes}, truth, tagsof


def values(sim, year, only=None):
    out = {}
    for name, v in sim.tax_benefit_system.variables.items():
        if only and name not in only: continue
        if str(v.definition_period) != "year": continue
        try:
            x = np.asarray(sim.calculate(name, year))
            out[name] = (v.entity.key, x.astype(str) if x.dtype == object else x)
        except Exception as err:
            out[name] = ("error", np.array([type(err).__name__]))
    return out


def digest(got):
    total = hashlib.sha256()
    for name in sorted(got):
        total.update(name.encode()); total.update(got[name][1].tobytes())
    return total.hexdigest()[:16]


OUT = "tax_credits working_tax_credit child_tax_credit housing_benefit council_tax_reduction scottish_child_payment best_start_foods best_start_grant cost_of_living_means_tested_payment targeted_childcare_entitlement extended_childcare_entitlement tax_free_childcare free_school_meals healthy_start_vouchers universal_credit household_net_income".split()


@pytest.mark.parametrize("year", range(2015, 2031))
def test_compare(year):
    warnings.simplefilter("ignore")
    rows = []
    for group in [["none", "newpay", "late"], ["neighbour", "neighbour"], ["both"], ["carried"]]:
        situation, truth, tags = draw(year, group, 0)
        pattern = group[-1]
        names = list(situation["people"])
        sim = Simulation(situation=situation)
        only = None if group[0] in ("none", "neighbour") else [C, "tax_credits_current_year_income", "tax_credits", "household_net_income"]
        new = values(sim, year, only)
        old = values(Simulation(situation=situation, reform=Old), year, only) if REPAIRED else new
        errors = [n for n in new if new[n][0] == "error"]
        moved, w = {}, {}
        for name, (entity, x) in old.items():
            y = new[name][1]
            d = x != y if entity == "error" or x.dtype.kind in "US" else ~((x == y) | ((x != x) & (y != y)))
            if d.any(): moved[name] = int(d.sum())
        near = far = same = 0; worst = [0, 0]; offs = []
        bypat = {}
        for person, (payment, (kind, weeks), pat) in truth.items():
            bypat.setdefault(pat, [0, 0, 0])
            i = names.index(person)
            total = float(np.asarray(sim.calculate(payment, year))[i])
            scale = total / round(sum(weeks), 2)
            law = sum(max(x * scale - 100, 0) for x in weeks)
            a, b = float(old[C][1][i]), float(new[C][1][i])
            if abs(a - b) < .005: same += 1; bypat[pat][0] += 1; continue
            gain = abs(a - law) - abs(b - law)
            offs.append([pat, kind, len(weeks), round(law), round(a), round(b)])
            bypat[pat][1 if gain > .01 else 2] += 1
            if gain > .01: near += 1; worst[0] = max(worst[0], gain)
            else: far += 1; worst[1] = max(worst[1], -gain)
        table = {}
        for name in OUT:
            if name in old and old[name][1].dtype.kind in "fi":
                d = new[name][1].astype(float) - old[name][1].astype(float)
                if (abs(d) > .005).any(): table[name] = [int((d > .005).sum()), round(float(max(d.max(), 0)), 2), int((d < -.005).sum()), round(float(max(-d.min(), 0)), 2)]
        d = new["household_net_income"][1] - old["household_net_income"][1]
        who = {}
        for h in np.flatnonzero(abs(d) > .005):
            for t in set(sum((tags[p] for p in names if p.startswith(f"h{h}f")), [])): who[t] = who.get(t, 0) + 1
        rows.append(dict(y=year, p=pattern, homes=len(situation["households"]), bypat=bypat, people=len(names), paid=len(truth), awards=int((new["tax_credits"][1] > 0).sum()), errors=errors[:3], newd=digest(new), oldd=digest(old), same=same, near=near, far=far, worst=[round(x, 2) for x in worst], offs=offs, table=table, who=who, moved=moved))
    import base64, zlib
    text = base64.b64encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n".join(f"ZZ{year}_{i:03d}|{text[i * 370:(i + 1) * 370]}" for i in range(-(-len(text) // 370))), pytrace=False)
