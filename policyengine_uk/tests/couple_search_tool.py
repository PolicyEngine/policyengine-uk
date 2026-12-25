"""Throwaway: every small home, premium with the change against the shared one."""

import itertools
import json
import sys
import time
from functools import lru_cache

import numpy as np
from policyengine_core.enums import EnumArray
from policyengine_core.periods import period as period_

from policyengine_uk import Simulation
from policyengine_uk.tests.main_attribution_copy import (
    is_cared_for_by_carer_benefit_recipient as MainAttribution,
)


CARED = "is_cared_for_by_carer_benefit_recipient"
FLAG = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
AA_STOP = "would_receive_aa_or_dla_care_but_for_hospital_stay"
OTHER_STOP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
STATED = "carer_benefit_for_caring_for_this_person"
KIND = "disability_benefit_stopped_by_hospital_stay"
SAME = "partners_care_for_same_severely_disabled_person"
NEW = "council_tax_reduction_pensioner_severe_disability_premium"
OLD = "pension_age_severe_disability_premium"
# stated: 0 none, 1 CA, 2 UC element, 3 CSP (order of the Enum)
S_NONE, S_CA, S_UC, S_CSP = 0, 1, 2, 3


def formula_globals(sim):
    variable = sim.tax_benefit_system.variables[NEW]
    formula = next(iter(variable.formulas.values()))
    return getattr(formula, "__wrapped__", formula).__globals__


YEARS = {
    "ENGLAND": [2015, 2016, 2017, 2022, 2023, 2026],
    "SCOTLAND": [2015, 2016, 2017, 2026],
    "WALES": [2015, 2016, 2017, 2022, 2026],
}


def flags(nation, year):
    """My own reading of the lists: ADP, CSP, UC element."""
    adp = nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2023)
    csp = nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2025)
    uc = year >= (2017 if nation == "WALES" else 2016)
    return adp, csp, uc


def population(year, person_unit, person_home):
    n = len(person_unit)
    sim = Simulation(situation={"people": {"x": {"age": {year: 40}}}})
    sim.build_from_ids(
        np.arange(n), person_unit, person_home, np.unique(person_unit),
        np.unique(person_home),
    )
    return sim


def put(sim, year, name, values):
    variable = sim.tax_benefit_system.variables[name]
    if variable.value_type.__name__ == "Enum":
        possible = variable.possible_values
        if isinstance(values, str):
            values = possible[values].index
        size = sim.populations[variable.entity.key].count
        values = EnumArray(
            np.broadcast_to(np.asarray(values), (size,)).astype(np.int16), possible
        )
    else:
        size = sim.populations[variable.entity.key].count
        values = np.broadcast_to(np.asarray(values), (size,)).copy()
    sim.delete_arrays(name, period_(year))
    sim.set_input(name, period_(year), values)


def constants(sim, year):
    for name, value in {
        "is_claimant_or_partner": True,
        "attendance_allowance": 0.0,
        "dla_sc_middle_plus": False,
        "armed_forces_independence_payment": 0.0,
        "is_child_or_qualifying_young_person_for_child_benefit": False,
        "is_liable_for_household_rent": False,
        "severe_disability_premium_joint_occupier_exclusion_applies": False,
        "council_tax_reduction_pensioner": True,
        "council_tax_reduction_liable_person": True,
        "has_attained_state_pension_credit_qualifying_age": True,
        "is_council_tax_reduction_applicant": False,
    }.items():
        put(sim, year, name, value)


def disability(sim, year, kind):
    """kind: 0 none, 1 listed everywhere (PIP), 2 ADP, 3 CDP."""
    put(sim, year, "pip_dl", np.where(kind == 1, 4000.0, 0.0))
    put(sim, year, "adp_daily_living", np.where(kind == 2, 4000.0, 0.0))
    put(sim, year, "has_middle_or_higher_cdp_care_award", kind == 3)


# ---------------------------------------------------------------- stage 2
# state of one of the couple: disability 0-3; stop 0 none, 1 AA/DLA, 2 the other
# group not stated, 3 PIP, 4 ADP, 5 PADP, 6 SADLA; blind; flag 0 none, 1 stopped
# carer not stated, 2 stopped carer stated CSP, 3 stated UC element.
STATES = np.array(list(itertools.product(range(4), range(7), range(2), range(4))))
NS = len(STATES)


def stop_counts(nation, year, stop):
    adp, _, _ = flags(nation, year)
    padp = nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2025)
    sadla = nation == "SCOTLAND" or (nation == "ENGLAND" and year >= 2026)
    return np.select(
        [stop == 0, stop <= 3, stop == 4, stop == 5, stop == 6],
        [False, True, adp, padp, sadla],
    ).astype(bool)


def flag_counts(nation, year, flag):
    _, csp, uc = flags(nation, year)
    return np.select([flag == 0, flag == 1, flag == 2, flag == 3], [False, True, csp, uc]).astype(bool)


def table(nation, year, single, couple_rate):
    """new, old and the law's value for every pair of states, resident and
    outcome. Shapes [NS, NS, bar, outcome]; outcome bits pA pB qA qB."""
    grid = np.array(
        np.meshgrid(np.arange(NS), np.arange(NS), np.arange(16), indexing="ij")
    ).reshape(3, -1)
    n = grid.shape[1]
    new, old, law, code = [np.zeros((3, n), np.int8) for _ in range(4)]
    unit = (np.arange(n)[:, None] * 2 + np.array([0, 0, 1])).ravel()
    sim = population(year, unit, np.repeat(np.arange(n), 3))
    constants(sim, year)
    put(sim, year, "country", nation)
    s = STATES[grid[:2]]  # [2, n, 4]
    p1, p2, q1, q2 = [((grid[2] >> i) & 1).astype(bool) for i in range(4)]
    put(sim, year, "is_couple", np.tile([True, False], n))
    adp, csp, uc = flags(nation, year)

    def rows(a, b, r):
        return np.stack([a, b, np.broadcast_to(r, a.shape)], 1).ravel()

    put(sim, year, "age", rows(np.full(n, 75.0), np.full(n, 73.0), 80.0))
    put(sim, year, AA_STOP, rows(s[0, :, 1] == 1, s[1, :, 1] == 1, False))
    put(sim, year, OTHER_STOP, rows(s[0, :, 1] >= 2, s[1, :, 1] >= 2, False))
    to_kind = np.array([0, 0, 0, 1, 2, 3, 4])
    put(sim, year, KIND, rows(to_kind[s[0, :, 1]], to_kind[s[1, :, 1]], 0))
    to_stated = np.array([S_NONE, S_NONE, S_CSP, S_UC])
    put(sim, year, STATED, rows(to_stated[s[0, :, 3]], to_stated[s[1, :, 3]], 0))
    put(sim, year, FLAG, rows(s[0, :, 3] > 0, s[1, :, 3] > 0, False))
    put(sim, year, CARED, rows(q1, q2, False))
    paid = rows(p1, p2, False)
    formula_globals(sim)["has_paid_carer"] = lambda person, period, **kwargs: paid
    # law: receipt that the scheme lists
    has_list = year >= 2022
    scot = nation == "SCOTLAND"
    ka, kb = s[0, :, 0], s[1, :, 0]

    def listed(k):
        return (k == 1) | ((k == 2) & (adp and has_list))

    def child(k):
        return (k == 3) & (scot and has_list)

    deem_a = stop_counts(nation, year, s[0, :, 1])
    deem_b = stop_counts(nation, year, s[1, :, 1])
    ra, rb = listed(ka), listed(kb)
    la, lb = ra | deem_a, rb | deem_b
    # as the partner: Scotland also lists Child Disability Payment
    pa, pb = la | child(ka), lb | child(kb)
    both = (la & pb) | (lb & pa)
    in_pay_a, in_pay_b = ra | child(ka), rb | child(kb)
    both_in_pay = (ra & in_pay_b) | (rb & in_pay_a)
    blind_a, blind_b = s[0, :, 2] == 1, s[1, :, 2] == 1
    fa = flag_counts(nation, year, s[0, :, 3])
    fb = flag_counts(nation, year, s[1, :, 3])
    ca, cb = fa | p1, fb | p2
    someone, virtue = ca | cb, ~both_in_pay
    pair_value = np.where(ca & cb, 0, np.where(someone | virtue, 1, 2))
    # para 6(3): a blind partner who doesn't meet (2)(b)(ii) is left out
    alone = (ra & ~pb & blind_b & ~p1) | (rb & ~pa & blind_a & ~p2)
    for bar in range(3):
        # bar 0: a blind resident; 1: a resident on CDP only, or ADP where
        # unlisted; 2: a resident who has neither
        disability(sim, year, rows(ka, kb, 3 if bar == 1 else 0))
        put(sim, year, "is_blind", rows(blind_a, blind_b, bar == 0))
        for name in ("receives_severe_disability_premium_qualifying_benefit",
                     "has_non_dependant_for_severe_disability_premium", NEW, OLD,
                     "severe_disability_premium",
                     "severe_disability_premium_before_non_dependant_test"):
            sim.delete_arrays(name, period_(year))
        v = np.asarray(sim.calculate(NEW, year))[::2]
        w = np.asarray(sim.calculate(OLD, year))[::2]
        new[bar] = np.rint(v / single).astype(int)
        old[bar] = np.rint(w / single).astype(int)
        assert np.allclose(new[bar] * single, v, atol=0.02)
        law[bar] = 0 if bar else np.where(both, pair_value, np.where(alone, 1, 0))
        code[bar] = np.select(
            [np.full(n, bar > 0), both & ca & cb, both & someone & virtue,
             both & someone, both & virtue],
            [1, 2, 3, 4, 5], default=6,
        )
    return [x.reshape(3, NS, NS, 16).transpose(1, 2, 0, 3) for x in (new, old, law, code)]


# ---------------------------------------------------------------- stage 1
# config of one person: t * 5 + c. c: 0 no carer benefit, 1 CA, 2 CSP, 3 UC
# element, 4 CSP and UC element.
# not named (inferred): t 0 not severely disabled, 1 severely disabled with a
# stopped carer, 2 stated none (or CA), 3 stated CSP, 4 stated UC.
# named: t 0 not a target, 1 named with none stated, 2 CA, 3 CSP, 4 UC.
G = 25
INF_STATED = np.array([0, 0, 0, S_CSP, S_UC])
NAM_STATED = np.array([0, 0, S_CA, S_CSP, S_UC])


class Homes:
    def __init__(self, year, layout, order, ages, size=G):
        """order: the roles in listing order; ages: age of each role."""
        self.year, self.layout, self.order = year, layout, order
        self.config = np.indices((G,) * 4).reshape(4, -1)
        n = self.n = self.config.shape[1]
        units = [0, 0, 1, 2] if layout == "211" else [0, 0, 1, 1]
        self.unit = (np.arange(n)[:, None] * 3 + np.array(units)[list(order)]).ravel()
        self.sim = population(year, self.unit, np.repeat(np.arange(n), 4))
        constants(self.sim, year)
        self.ages = ages
        self.p("age", np.broadcast_to(np.array(ages, float)[:, None], (4, n)))
        self.units = np.unique(self.unit)
        self.put("is_couple", (self.units % 3 == 0) | (layout == "22"))
        self.person = self.sim.populations["person"]

    def put(self, name, values):
        put(self.sim, self.year, name, values)

    def p(self, name, by_role):
        self.put(name, np.asarray(by_role)[list(self.order)].T.ravel())

    def back(self, values):
        out = np.empty((4, self.n), bool)
        got = np.asarray(values).reshape(self.n, 4).T
        for i, role in enumerate(self.order):
            out[role] = got[i]
        return out

    def carers(self, claims=(True, False)):
        c = self.config % 5
        self.p("receives_carers_allowance", c == 1)
        self.p("receives_carer_support_payment", (c == 2) | (c == 4))
        self.p("receives_carer_benefit", (c == 1) | (c == 2) | (c == 4))
        self.p("has_uc_award_with_carer_element", c >= 3)
        head = np.zeros((4, self.n), bool)
        head[0] = True
        self.p("is_resolved_household_head", head)
        k = self.units % 3
        self.put("council_tax_reduction_claimant_benunit",
                 np.where(k == 0, claims[0], claims[1]))

    def same(self, ab, cd):
        k = self.units % 3
        single = self.layout == "211"
        self.put(SAME, np.where(k == 0, ab, True if single else cd))

    def paid(self, nation):
        """Run the change's premium for these homes and keep whom its
        has_paid_carer finds."""
        k = self.units % 3
        disability(self.sim, self.year, np.ones(4 * self.n, int))
        self.put("is_blind", False)
        self.p(OTHER_STOP, np.zeros((4, self.n), bool))
        self.p(AA_STOP, np.ones((4, self.n), bool))
        self.p(KIND, np.zeros((4, self.n), int))
        self.put("country", nation)
        store, seen = formula_globals(self.sim), []
        real = store["has_paid_carer"]

        def watched(person, period, **kwargs):
            seen.append(np.array(real(person, period, **kwargs)))
            return seen[-1]

        store["has_paid_carer"] = watched
        self.sim.calculate(NEW, self.year)
        store["has_paid_carer"] = real
        assert len(seen) == 1 and len(k)
        return seen[0]


def swap2(o):
    return ((o & 1) << 1) | ((o >> 1) & 1) | ((o & 4) << 1) | ((o & 8) >> 1)


CARERS = ["none", "CA", "CSP", "UC", "CSP+UC"]


def main_attr(homes, targets):
    """main's own formula, on a changed list of who could be cared for."""
    homes.p("is_severely_disabled_for_carers_allowance", targets)
    return homes.back(
        MainAttribution.formula(homes.person, period_(homes.year), None)
    )


PLACE = {(False, False): ("ENGLAND", 2015), (False, True): ("ENGLAND", 2017),
         (True, False): ("SCOTLAND", 2015), (True, True): ("SCOTLAND", 2026)}


def inferred(job):
    """Nobody is named: main's attribution and the change's, for every config."""
    layout, position, ab, cd, csp, uc = job
    ages = {
        ("211", 0): (75, 73, 60, 50), ("211", 1): (75, 73, 80, 50), ("211", 2): (75, 73, 85, 80),
        ("22", 0): (75, 73, 60, 50), ("22", 1): (75, 73, 85, 80),
    }[layout, position]
    nation, year = PLACE[csp, uc]
    homes = Homes(year, layout, (0, 1, 2, 3), ages)
    homes.carers()
    homes.same(ab, cd)
    t, c = homes.config // 5, homes.config % 5
    homes.p(FLAG, t == 1)
    homes.p(STATED, INF_STATED[t])
    q = main_attr(homes, t >= 1)
    # the changed file's own shared attribution must be main's
    homes.sim.delete_arrays(CARED, period_(year))
    same = np.array_equal(homes.back(homes.sim.calculate(CARED, year)), q)
    p = homes.back(homes.paid(nation))
    out = (p[0] * 1 + p[1] * 2 + q[0] * 4 + q[1] * 8).astype(np.uint8)
    # why somebody of the couple has a carer now and hadn't on main
    moved = (p[:2] & ~q[:2]).any(0)
    q1 = main_attr(homes, t >= 2)
    unlisted = ((t == 3) & (not csp)) | ((t == 4) & (not uc))
    q2 = main_attr(homes, (t >= 2) & ~unlisted)
    tag = np.where(~moved, 0, np.where((p[:2] <= q1[:2]).all(0), 1,
                   np.where((p[:2] <= q2[:2]).all(0), 2, 3))).astype(np.uint8)
    # could an unlisted carer at home care for that person instead?
    has_unlisted = (((c == 2) & (not csp)) | ((c == 3) & (not uc)) | ((c == 4) & (not uc) & (not csp)))
    amb = np.zeros(homes.n, bool)
    for x in range(2):
        others = np.arange(4) != x
        amb |= p[x] & (t[x] == 2) & has_unlisted[others].any(0)
    tag = tag + 4 * amb.astype(np.uint8)
    return out, tag, same


@lru_cache(maxsize=None)
def matchings(wanted, paid, listed):
    """All the ways to give distinct carers at home to the people named that are
    as full as can be: stated matches first, then all. For each: who has a listed
    carer (True where nobody at home was found) and how many listed carers are used."""
    people = [i for i in range(4) if wanted[i] is not None]
    best, found = (-1, -1), set()

    def go(k, used, got):
        nonlocal best, found
        if k == len(people):
            score = (sum(1 for i, x in got if wanted[i] != 0), len(got))
            if score > best:
                best, found = score, set()
            if score == best:
                held = dict(got)
                found.add((
                    tuple(bool(listed[held[i]]) if i in held else True for i in range(4)),
                    sum(bool(listed[x]) for x in held.values()),
                    tuple(i in held for i in range(4)),
                ))
            return
        i = people[k]
        for x in range(4):
            if x != i and paid[x] is not None and x not in used and wanted[i] in (0, paid[x]):
                go(k + 1, used | {x}, got + ((i, x),))
        go(k + 1, used, got)

    go(0, frozenset(), ())
    return found


def named_tag(config, csp, uc, p, a, b):
    """0 every equally full matching leaves this person of the couple a listed
    carer; 1 another gives them an unlisted one but uses fewer listed carers;
    2 another gives them an unlisted one, uses as many listed carers, but finds
    a carer at home for other people; 3 the same with the same people matched;
    9 the change's answer is no full matching at all."""
    t = [x // 5 for x in config]
    c = [x % 5 for x in config]
    if uc:  # a partner's element for the same person adds no carer
        for (i, j), same in (((0, 1), a), ((2, 3), b)):
            for x, y in ((i, j), (j, i)):
                if same and c[x] == 3 and c[y] in (1, 2, 4):
                    c[x] = 0
    kind = {0: None, 1: S_CA, 2: S_CSP, 3: S_UC, 4: S_UC}
    paid = tuple(kind[x] for x in c)
    listed = tuple({0: False, 1: True, 2: csp, 3: uc, 4: csp or uc}[x] for x in c)
    wanted = tuple(None if x == 0 else int(NAM_STATED[x]) for x in t)
    counts = {0: True, S_CA: True, S_CSP: csp, S_UC: uc}
    found = matchings(wanted, paid, listed)
    ours = [m for m in found if all(
        (m[0][i] if wanted[i] == 0 else counts[wanted[i]]) == p[i] for i in range(4) if t[i])]
    if not ours:
        return 9
    used = max(m[1] for m in ours)
    matched = {m[2] for m in ours}
    tag = 0
    for x in range(2):
        if p[x] and wanted[x] == 0:
            for m in found:
                if not m[0][x]:
                    tag = max(tag, 1 if m[1] < used else 3 if m[2] in matched else 2)
    return tag


def named(job):
    layout, claims, ages, order, ab, cd, csp, uc = job
    nation, year = PLACE[csp, uc]
    homes = Homes(year, layout, order, ages)
    homes.carers(claims)
    homes.same(ab, cd)
    t = homes.config // 5
    homes.p(FLAG, np.zeros((4, homes.n), bool))
    homes.p(STATED, NAM_STATED[t])
    homes.p("is_severely_disabled_for_carers_allowance", t > 0)
    homes.p(CARED, t > 0)
    p = homes.back(homes.paid(nation))
    out = (p[0] * 1 + p[1] * 2 + (t[0] > 0) * 4 + (t[1] > 0) * 8).astype(np.uint8)
    tag = np.zeros(homes.n, np.uint8)
    c = homes.config % 5
    unl = ((c == 2) & (not csp)) | ((c == 3) & (not uc)) | ((c == 4) & (not uc) & (not csp))
    look = unl.any(0) & ((p[0] & (t[0] == 1)) | (p[1] & (t[1] == 1)))
    for i in np.flatnonzero(look):
        tag[i] = named_tag(tuple(int(v) for v in homes.config[:, i]), csp, uc, p[:, i], ab, cd and layout == "22")
    return out, tag, True


def direct(out, homes_job, mode, nation, year, tab, rng):
    """Whole homes through the unpatched formula: random states of the couple and
    residents laid over every config; must equal the table's answer."""
    adp, csp, uc = flags(nation, year)
    if mode == "inferred":
        layout, position, ab, cd, _, _ = homes_job
        ages = {("211", 0): (75, 73, 60, 50), ("211", 1): (75, 73, 80, 50), ("211", 2): (75, 73, 85, 80),
                ("22", 0): (75, 73, 60, 50), ("22", 1): (75, 73, 85, 80)}[layout, position]
        homes = Homes(year, layout, (0, 1, 2, 3), ages)
        homes.carers()
    else:
        layout, claims, ages, order, ab, cd, _, _ = homes_job
        homes = Homes(year, layout, order, ages)
        homes.carers(claims)
    homes.same(ab, cd)
    homes.put("country", nation)
    n = homes.n
    t = homes.config // 5
    disab = np.where(t > 0, 1, 0)
    if mode == "named":
        disab = rng.integers(0, 2, (4, n))
    if year >= 2022:
        unlisted = 3 if adp else 2
        disab = np.where((disab == 1) & (rng.random((4, n)) < 0.2), unlisted, disab)
    blind = rng.random((4, n)) < 0.5
    blind[2:] |= (disab[2:] == 0) & (rng.random((2, n)) < 0.9)
    stop = np.where(rng.random((4, n)) < 0.5, rng.integers(0, 7, (4, n)), 0)
    named_too = np.zeros((4, n), bool)
    if mode == "inferred":
        stated_flag = rng.integers(1, 4, (4, n))
        flag = np.where(t == 1, stated_flag, 0)
        stated = np.where(t == 1, np.array([0, 0, S_CSP, S_UC])[flag], INF_STATED[t])
    else:
        flag = np.where(t == 0, rng.integers(0, 4, (4, n)), 0)
        named_too = (flag > 0) & (rng.random((4, n)) < 0.5)
        stated = np.where(t == 0, np.array([0, 0, S_CSP, S_UC])[flag], NAM_STATED[t])
        homes.p(CARED, (t > 0) | named_too)
    homes.p(FLAG, flag > 0)
    homes.p(STATED, stated)
    disability(homes.sim, year, disab[list(homes.order)].T.ravel())
    homes.p("is_blind", blind)
    homes.p(AA_STOP, stop == 1)
    homes.p(OTHER_STOP, stop >= 2)
    homes.p(KIND, np.array([0, 0, 0, 1, 2, 3, 4])[stop])
    if mode == "inferred":
        homes.sim.delete_arrays("is_severely_disabled_for_carers_allowance", period_(year))
    first = homes.units % 3 == 0
    new = np.asarray(homes.sim.calculate(NEW, year))[first]
    old = np.asarray(homes.sim.calculate(OLD, year))[first]
    p = homes.sim.tax_benefit_system.parameters(period_(year)).gov.dwp.disability_premia
    single = float(p.severe_single) * 52
    listed = (disab == 1) | ((disab == 2) & adp)
    shared = disab > 0
    plain = (~shared & ~blind)[2:].any(0)
    odd = (shared & ~listed & ~blind)[2:].any(0)
    bar = np.where(plain, 2, np.where(odd, 1, 0))
    state = disab * 56 + stop * 8 + blind * 4 + flag
    o = out.astype(int)
    if mode == "named":
        counts = flag_counts(nation, year, flag)
        for x in range(2):
            o = o | (named_too[x] * (4 << x)) | ((named_too[x] & counts[x]) * (1 << x))
    want_new = tab[0][state[0], state[1], bar, o] * single
    want_old = tab[1][state[0], state[1], bar, o] * single
    bad = ~(np.isclose(new, want_new, atol=0.05) & np.isclose(old, want_old, atol=0.05))
    singles = homes.units % 3 != 0
    if layout == "211":
        a = np.asarray(homes.sim.calculate(NEW, year))[singles]
        b = np.asarray(homes.sim.calculate(OLD, year))[singles]
        assert np.array_equal(a, b)
    return n, int(bad.sum()), int((new < old - 0.01).sum()), int((new > old + 0.01).sum())


def report(name, data):
    print("@@" + name + "@@" + json.dumps(data).replace(" ", ""), flush=True)


def base_options(mode, t, year):
    """States of one of the couple that go with target state t: index into
    STATES, and the outcome bits (cared p, cared q) its own naming adds."""
    d, flag = STATES[:, 0], STATES[:, 3]
    real = (d <= 1) | (year >= 2022)
    if mode == "inferred":
        ok = real & ([d == 0, (d > 0) & (flag > 0)][t] if t < 2 else (d > 0) & (flag == 0))
        i = np.flatnonzero(ok)
        return np.stack([i, np.zeros_like(i), np.zeros_like(i)], 1)
    if t:
        i = np.flatnonzero(real & (flag == 0))
        return np.stack([i, np.zeros_like(i), np.zeros_like(i)], 1)
    i = np.flatnonzero(real)
    j = np.flatnonzero(real & (flag > 0))
    return np.concatenate([
        np.stack([i, np.zeros_like(i), np.zeros_like(i)], 1),
        np.stack([j, np.ones_like(j), np.ones_like(j)], 1),
    ])


OUT = np.arange(16)


def pair_masks(tab, nation, year, oa, ob):
    """For each pair of options: bit masks over the config's outcome for a
    difference, a loss; and the loss's code by outcome."""
    new, old, law, code = tab
    n1, n2 = len(oa), len(ob)
    diff = np.zeros((3, n1, n2), np.uint32)
    less = np.zeros((3, n1, n2), np.uint32)
    codes = np.zeros((3, n1, n2, 16), np.int8)
    ca = flag_counts(nation, year, STATES[oa[:, 0], 3])
    cb = flag_counts(nation, year, STATES[ob[:, 0], 3])
    ea = oa[:, 2] * 4 + (oa[:, 1] * ca)
    eb = ob[:, 2] * 8 + (ob[:, 1] * cb) * 2
    extra = ea[:, None] | eb[None, :]
    for o in range(16):
        oo = extra | o
        for bar in range(3):
            v = new[oa[:, 0][:, None], ob[:, 0][None, :], bar, oo]
            w = old[oa[:, 0][:, None], ob[:, 0][None, :], bar, oo]
            x = law[oa[:, 0][:, None], ob[:, 0][None, :], bar, oo]
            k = code[oa[:, 0][:, None], ob[:, 0][None, :], bar, oo]
            diff[bar] |= (v != w).astype(np.uint32) << o
            less[bar] |= (v < w).astype(np.uint32) << o
            # 7: the law gives more than the change does
            codes[bar, :, :, o] = np.where(v < w, np.where(x > v, 7, k), 0)
    return diff, less, codes


def resident_weights(year, layout):
    """Ways for two residents of configs (mC, mD) to give each bar, in order;
    and for two alike."""
    t = np.arange(G) // 5
    # options: clear (blind, or a listed benefit), odd (unlisted benefit), plain
    clear = np.ones(G)
    if layout == "211":
        clear[0] += 1  # nobody there
    odd = ((t > 0) & (year >= 2022)).astype(float)
    plain = (t == 0).astype(float)
    a = clear + odd
    w = np.stack([
        np.outer(clear, clear),
        np.outer(a, a) - np.outer(clear, clear),
        np.outer(a + plain, a + plain) - np.outer(a, a),
    ])
    same = np.stack([np.diag(clear), np.diag(odd), np.diag(plain)])
    return w, same


def join(mode, layout, arrs, both_carers, nation, year, tab, only=None):
    """arrs: list of outcome arrays (one for each order) with their tags."""
    shape = (G,) * 4
    mask = np.zeros(shape, np.uint32)
    for out, tag in arrs:
        o = out.reshape(shape)
        keep = np.ones(shape, np.uint32)
        if only == "moved":  # just the orders in which a carer moved with no cause
            keep = (tag.reshape(shape) % 4 == 3).astype(np.uint32)
        x = keep << o.astype(np.uint32)
        y = keep << swap2(o).astype(np.uint32)
        for m in (x, y.transpose(1, 0, 2, 3)):
            mask |= m | m.transpose(0, 1, 3, 2)
    names, code = np.unique(mask, return_inverse=True)
    code = code.reshape(shape)
    w, alike = resident_weights(year, layout)
    ab_ok, cd_ok = both_carers
    c = np.arange(G) % 5
    two = np.outer(c > 0, c > 0)
    wab = two if ab_ok else np.ones((G, G))
    w = w * (two if cd_ok else 1)
    alike = alike * (two if cd_ok else 1)
    k = len(names)
    total = differ = less_n = 0.0
    lines = np.zeros((8, 10))
    examples = {}
    t = np.arange(G) // 5
    for ta in range(5):
        oa = base_options(mode, ta, year)
        for tb in range(5):
            ob = base_options(mode, tb, year)
            diff, less, codes = pair_masks(tab, nation, year, oa, ob)
            if only:
                want = codes == (2 if only == "moved" else 7)
                less = (want.astype(np.uint32) << OUT.astype(np.uint32)).sum(-1).astype(np.uint32)
            A, B = np.flatnonzero(t == ta), np.flatnonzero(t == tb)
            sub = code[np.ix_(A, B)]
            wsub = wab[np.ix_(A, B)]
            for bar in range(3):
                d = ((diff[bar][..., None] & names) != 0).sum((0, 1)).astype(float)
                l = ((less[bar][..., None] & names) != 0).sum((0, 1)).astype(float)
                for g, res in ((0, w[bar]), (1, alike[bar])):
                    ww = (wsub[:, :, None, None] * res)
                    h = np.bincount(sub.ravel(), ww.ravel(), k)
                    total += h.sum() * len(oa) * len(ob) / 4
                    differ += (h * d).sum() / 4
                    less_n += (h * l).sum() / 4
                    if ta == tb:  # the two of the couple alike
                        dd = ((np.diagonal(diff[bar])[:, None] & names) != 0).sum(0)
                        ll = ((np.diagonal(less[bar])[:, None] & names) != 0).sum(0)
                        ii = np.arange(len(A))
                        h = np.bincount(sub[ii, ii].ravel(), ww[ii, ii].ravel(), k)
                        total += h.sum() * len(oa) / 4
                        differ += (h * dd).sum() / 4
                        less_n += (h * ll).sum() / 4
                # by cause, for every order on its own
                if only or not less[bar].any():
                    continue
                cc = np.stack([(codes[bar] == q).sum((0, 1)) for q in range(8)])  # [8, 16]
                for number, (out, tag) in enumerate(arrs):
                    o = out.reshape(shape)[np.ix_(A, B)]
                    g = tag.reshape(shape)[np.ix_(A, B)]
                    ww = wsub[:, :, None, None] * w[bar]
                    h = np.bincount((g.astype(int) * 16 + o).ravel(), ww.ravel(), 160).reshape(10, 16)
                    part = cc.astype(float) @ h.T
                    lines += part
                    for q, g_ in np.argwhere(part > 0):
                        if q == 0 or (q, g_) in examples:
                            continue
                        for z in np.flatnonzero((h[g_] > 0) & (cc[q] > 0))[:1]:
                            i, j, r1, r2 = np.argwhere((g == g_) & (o == z) & (ww > 0))[0]
                            u, v = np.argwhere(codes[bar, :, :, z] == q)[0]
                            examples[(q, g_)] = [
                                nation, year, layout, number, int(bar), int(z),
                                STATES[oa[u, 0]].tolist() + [int(oa[u, 2]), int(A[i])],
                                STATES[ob[v, 0]].tolist() + [int(ob[v, 2]), int(B[j])],
                                int(r1), int(r2)]
    return total, differ, less_n, lines, examples


def rates(nation, year):
    sim = Simulation(situation={"people": {"x": {"age": {year: 40}}}})
    p = sim.tax_benefit_system.parameters(period_(year)).gov.dwp.disability_premia
    return float(p.severe_single) * 52, float(p.severe_couple) * 52


def wait_for(folder, names):
    while not all((folder / f"{x}.done").exists() for x in names):
        if list(folder.glob("*.failed")):
            sys.exit("another shard failed")
        time.sleep(1)


def full(mode, shard, folder):
    pairs = [(x, y) for x in YEARS for y in YEARS[x]]
    for i, (nation, year) in enumerate(pairs):
        if i % 4 == shard:
            np.savez(folder / f"tab-{nation}-{year}.npz", *table(nation, year, *rates(nation, year)))
            (folder / f"tab-{nation}-{year}.done").touch()
    report("tables", round(time.time() - start))
    classes = list(PLACE)
    jobs = []
    for csp, uc in classes:
        if mode == "inferred":
            for ab in (False, True):
                jobs += [("211", x, ab, True, csp, uc) for x in range(3)]
                jobs += [("22", x, ab, cd, csp, uc) for x in range(2) for cd in (False, True)]
        else:
            young, tied = (75, 73, 60, 50), (75, 75, 75, 75)
            for ab in (False, True):
                for cd in (False, True):
                    for layout in ("211", "22"):
                        if layout == "211" and not cd:
                            continue
                        for ages, order in ((young, (0, 1, 2, 3)), (young, (1, 0, 2, 3)),
                                            (tied, (0, 1, 2, 3)), (tied, (3, 2, 1, 0))):
                            jobs.append((layout, (True, False), ages, order, ab, cd, csp, uc))
    rng = np.random.default_rng(shard)
    checked = np.zeros(4, int)
    run = inferred if mode == "inferred" else named
    reps = {k: [x for x in pairs if flags(*x)[1:] == k] for k in classes}
    for i, job in enumerate(jobs):
        if i % 4 != shard:
            continue
        out, tag, same = run(job)
        assert same, "the shared attribution moved"
        np.savez(folder / f"job-{i}.npz", out, tag)
        (folder / f"job-{i}.done").touch()
        nation, year = reps[job[-2:]][int(rng.integers(len(reps[job[-2:]])))]
        wait_for(folder, [f"tab-{nation}-{year}"])
        tab = [np.load(folder / f"tab-{nation}-{year}.npz")[f"arr_{x}"] for x in range(4)]
        checked += np.array(direct(out, job, mode, nation, year, tab, rng))
    report("direct", [round(time.time() - start), checked.tolist()])
    wait_for(folder, [f"job-{i}" for i in range(len(jobs))])
    for i, (nation, year) in enumerate(pairs):
        if i % 4 != shard:
            continue
        tab = [np.load(folder / f"tab-{nation}-{year}.npz")[f"arr_{x}"] for x in range(4)]
        sums, lines, examples = np.zeros(3), np.zeros((8, 10)), {}
        sizes = {}
        groups = {}
        for j, job in enumerate(jobs):
            if job[-2:] == flags(nation, year)[1:]:
                groups.setdefault((job[0],) + job[-4:-2], []).append(j)
        for (layout, ab, cd), members in groups.items():
            arrs = []
            for j in members:
                z = np.load(folder / f"job-{j}.npz")
                arrs.append((z["arr_0"], z["arr_1"]))
            a, b, c, l, e = join(mode, layout, arrs, (ab, cd and layout == "22"), nation, year, tab)
            sums += [a, b, c]
            lines += l
            for key, value in e.items():
                examples.setdefault(key, value)
        report("homes", [nation, year, mode] + [int(x) for x in sums])
        report("kinds", [nation[0] + str(year), {f"{q}/{g}": int(lines[q, g]) for q, g in np.argwhere(lines > 0) if q}])
        report("example", [[f"{q}/{g}", v[3:]] if False else [f"{q}/{g}", v[2:]] for (q, g), v in sorted(examples.items())
                           if (q == 7 or g > 0) and year in (2015, 2017, 2023, 2026)])
    report("end", round(time.time() - start))


def patterns(shard, folder):
    """Every config in which somebody of the couple has a carer now, hadn't on
    main, and neither a stopped award nor a stated benefit is the cause."""
    csp, uc = False, True
    jobs = []
    for ab in (False, True):
        jobs += [("211", x, ab, True, csp, uc) for x in range(3)]
        jobs += [("22", x, ab, cd, csp, uc) for x in range(2) for cd in (False, True)]
    seen, bad, first = {}, 0, {}
    names = ["none", "CA", "CSP", "UC", "CSP+UC"]
    for i, job in enumerate(jobs):
        if i % 4 != shard:
            continue
        out, tag, _ = inferred(job)
        np.savez(folder / f"job-{i}.npz", out, tag)
        (folder / f"job-{i}.done").touch()
        layout, _, ab, cd = job[:4]
        config = np.indices((G,) * 4).reshape(4, -1)
        c = config % 5
        moved = tag % 4 == 3

        def pair(x, y, same):
            """partners taken to care for the same person: one paid Carer Support
            Payment, neither Carer's Allowance, the other with an element"""
            if not same:
                return np.zeros(c.shape[1], bool)
            unlisted = np.isin(c[x], (2, 4)) & np.isin(c[y], (3, 4)) | np.isin(c[y], (2, 4)) & np.isin(c[x], (3, 4))
            return unlisted & (c[x] != 1) & (c[y] != 1)

        own, other = pair(0, 1, ab), pair(2, 3, cd and layout == "22")
        for key, hit in (("own couple", moved & own & ~other), ("other couple", moved & other & ~own),
                         ("both couples", moved & own & other), ("neither", moved & ~own & ~other)):
            seen[key] = seen.get(key, 0) + int(hit.sum())
            for z in np.flatnonzero(hit)[:1]:
                first.setdefault(key, [list(job[:4]), int(out[z]), [f"t{v // 5} {names[v % 5]}" for v in config[:, z]]])
        bad += int((moved & ~own & ~other).sum())
        # the plainest ones: C on CSP alone, D on the element alone
        plain = moved & (c[2] == 2) & (c[3] == 3) & (c[0] == 0) & (c[1] == 0)
        seen["C CSP, D UC, couple no carers"] = seen.get("C CSP, D UC, couple no carers", 0) + int(plain.sum())
    report("patterns", [seen, "with no such pair", bad])
    report("first", first)
    wait_for(folder, [f"job-{i}" for i in range(len(jobs))])
    years = [("ENGLAND", 2016), ("ENGLAND", 2022), ("ENGLAND", 2023), ("WALES", 2026)]
    nation, year = years[shard]
    tab = table(nation, year, *rates(nation, year))
    groups = {}
    for j, job in enumerate(jobs):
        groups.setdefault((job[0],) + job[2:4], []).append(j)
    sums = {}
    for (layout, ab, cd), members in groups.items():
        arrs = []
        for j in members:
            z = np.load(folder / f"job-{j}.npz")
            arrs.append((z["arr_0"], z["arr_1"]))
        r = join("inferred", layout, arrs, (ab, cd and layout == "22"), nation, year, tab, "moved")
        sums[f"{layout} same AB {ab} CD {cd}"] = int(r[2])
    report("without a rule", [nation, year, sum(sums.values()), sums])


if __name__ == "__main__":
    mode, shard = sys.argv[1], int(sys.argv[2])
    start = time.time()
    if mode != "smoke":
        from pathlib import Path

        where = Path(sys.argv[3])
        try:
            patterns(shard, where) if mode == "patterns" else full(mode, shard, where)
        except BaseException:
            (where / f"{shard}.failed").touch()
            raise
    if mode == "smoke":
        jobs = [("ENGLAND", 2015), ("SCOTLAND", 2026), ("WALES", 2026), ("ENGLAND", 2023)]
        nation, year = jobs[shard]
        sim = Simulation(situation={"people": {"x": {"age": {year: 40}}}})
        p = sim.tax_benefit_system.parameters(period_(year)).gov.dwp.disability_premia
        single = float(p.severe_single) * 52
        tab = table(nation, year, single, float(p.severe_couple) * 52)
        t1 = time.time()
        new, old, law, code = tab
        less = new < old
        report("table", [nation, year, round(t1 - start), int(new.size), int((new != old).sum()), int(less.sum()),
                         "law above new, among less", int((less & (law > new)).sum()),
                         "codes", np.bincount(code[less], minlength=7).tolist()])
        ex = np.argwhere(less & (law > new))[:4]
        report("above", [[STATES[e[0]].tolist(), STATES[e[1]].tolist(), int(e[2]), int(e[3]), int(new[tuple(e)]), int(old[tuple(e)]), int(law[tuple(e)])] for e in ex])
        adp, csp, uc = flags(nation, year)
        rng = np.random.default_rng(shard)
        job = ("211", 1, True, True, csp, uc)
        out, tag, same = inferred(job)
        t2 = time.time()
        report("inferred", [round(t2 - t1), same, np.bincount(tag, minlength=8).tolist(), np.bincount(out, minlength=16).tolist()])
        report("direct", list(direct(out, job, "inferred", nation, year, tab, rng)) + [round(time.time() - t2)])
        t3 = time.time()
        job = ("22", (True, False), (75, 73, 85, 80), (1, 0, 2, 3), True, True, csp, uc)
        out, tag, same = named(job)
        t4 = time.time()
        report("named", [round(t4 - t3), np.bincount(tag, minlength=10).tolist(), np.bincount(out, minlength=16).tolist()])
        report("direct", list(direct(out, job, "named", nation, year, tab, rng)) + [round(time.time() - t4)])
