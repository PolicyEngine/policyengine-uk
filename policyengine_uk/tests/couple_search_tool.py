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
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction import (
    council_tax_reduction_pensioner_severe_disability_premium as module,
)
from policyengine_uk.variables.household.demographic.carer_benefit_for_caring_for_this_person import (
    CarerBenefitForCaringForThisPerson as Stated,
)
from policyengine_uk.variables.household.demographic.disability_benefit_stopped_by_hospital_stay import (
    DisabilityBenefitStoppedByHospitalStay as StopKind,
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
real_has_paid_carer = module.has_paid_carer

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


def carer_outcome_patch(paid):
    def patched(person, period, **kwargs):
        return paid

    return patched


def table(nation, year, single, couple_rate):
    """new, old and the law's value for every pair of states, resident and
    outcome. Shapes [NS, NS, bar, outcome]; outcome bits pA pB qA qB."""
    pairs = np.array(np.meshgrid(np.arange(NS), np.arange(NS), indexing="ij")).reshape(2, -1)
    n = pairs.shape[1]
    new = np.zeros((n, 3, 16), np.int8)
    old = np.zeros_like(new)
    law = np.zeros_like(new)
    code = np.zeros_like(new)
    unit = (np.arange(n)[:, None] * 2 + np.array([0, 0, 1])).ravel()
    home = np.repeat(np.arange(n), 3)
    sim = population(year, unit, home)
    constants(sim, year)
    put(sim, year, "country", nation)
    s = STATES[pairs]  # [2, n, 4]
    is_couple = np.tile([True, False], n)
    put(sim, year, "is_couple", is_couple)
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
    # law: receipt that the scheme lists
    has_list = year >= 2022
    ka, kb = s[0, :, 0], s[1, :, 0]
    listed = lambda k: (k == 1) | ((k == 2) & adp & has_list)
    shared = lambda k: (k == 1) | ((k >= 2) & has_list)
    deem_a, deem_b = stop_counts(nation, year, s[0, :, 1]), stop_counts(nation, year, s[1, :, 1])
    ra, rb = listed(ka), listed(kb)
    la, lb = ra | deem_a, rb | deem_b
    scot = nation == "SCOTLAND"
    pa, pb = la | (scot & has_list & (ka == 3)), lb | (scot & has_list & (kb == 3))
    both = (la & lb) | (scot & ((la & pb) | (lb & pa)))
    in_pay_a, in_pay_b = ra | (scot & has_list & (ka == 3)), rb | (scot & has_list & (kb == 3))
    both_in_pay = (ra & rb) | (scot & ((ra & in_pay_b) | (rb & in_pay_a)))
    blind_a, blind_b = s[0, :, 2] == 1, s[1, :, 2] == 1
    fa, fb = flag_counts(nation, year, s[0, :, 3]), flag_counts(nation, year, s[1, :, 3])
    for bar in range(3):
        # bar 0: a blind resident; 1: a resident on CDP only, or ADP where unlisted;
        # 2: a resident who has neither
        disability(sim, year, rows(ka, kb, 3 if bar == 1 else 0))
        put(sim, year, "is_blind", rows(blind_a, blind_b, bar == 0))
        barred = (bar == 2) | (bar == 1)
        for name in ("receives_severe_disability_premium_qualifying_benefit",
                     "has_non_dependant_for_severe_disability_premium"):
            sim.delete_arrays(name, period_(year))
        for o in range(16):
            p1, p2, q1, q2 = [(o >> i) & 1 for i in range(4)]
            put(sim, year, CARED, np.tile([bool(q1), bool(q2), False], n))
            module.has_paid_carer = carer_outcome_patch(np.tile([bool(p1), bool(p2), False], n))
            for name in (NEW, OLD, "severe_disability_premium",
                         "severe_disability_premium_before_non_dependant_test"):
                sim.delete_arrays(name, period_(year))
            v = np.asarray(sim.calculate(NEW, year))[::2]
            w = np.asarray(sim.calculate(OLD, year))[::2]
            new[:, bar, o] = np.rint(v / single).astype(int)
            old[:, bar, o] = np.rint(w / single).astype(int)
            assert np.allclose(new[:, bar, o] * single, v, atol=0.02)
            ca, cb = fa | bool(p1), fb | bool(p2)
            someone = ca | cb
            virtue = ~both_in_pay
            pair_value = np.where(ca & cb, 0, np.where(someone | virtue, 1, 2))
            # para 6(3): a blind partner who doesn't meet (2)(b)(ii) is left out
            alone_a = ra & ~pb & blind_b & (not p1)
            alone_b = rb & ~pa & blind_a & (not p2)
            value = np.where(both, pair_value, np.where(alone_a | alone_b, 1, 0))
            law[:, bar, o] = 0 if barred else value
            code[:, bar, o] = np.select(
                [np.full(n, barred), both & ca & cb, both & someone & virtue, both & someone, both & virtue],
                [1, 2, 3, 4, 5], default=6,
            )
    module.has_paid_carer = real_has_paid_carer
    shape = (NS, NS, 3, 16)
    return [x.reshape(shape) for x in (new, old, law, code)]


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

    def paid(self, csp, uc):
        flag = self.sim.calculate(FLAG, self.year)
        m = self.n * 4
        return real_has_paid_carer(
            self.person, period_(self.year), award_stopped=np.asarray(flag).astype(bool),
            support_payment_counts=np.full(m, csp), carer_element_counts=np.full(m, uc),
        )


def swap2(o):
    return ((o & 1) << 1) | ((o >> 1) & 1) | ((o & 4) << 1) | ((o & 8) >> 1)


CARERS = ["none", "CA", "CSP", "UC", "CSP+UC"]


def main_attr(homes, targets):
    """main's own formula, on a changed list of who could be cared for."""
    homes.p("is_severely_disabled_for_carers_allowance", targets)
    return homes.back(
        MainAttribution.formula(homes.person, period_(homes.year), None)
    )


def inferred(job):
    """Nobody is named: main's attribution and the change's, for every config."""
    layout, position, ab, cd, csp, uc = job
    ages = {
        ("211", 0): (75, 73, 60, 50), ("211", 1): (75, 73, 80, 50), ("211", 2): (75, 73, 85, 80),
        ("22", 0): (75, 73, 60, 50), ("22", 1): (75, 73, 85, 80),
    }[layout, position]
    homes = Homes(2016, layout, (0, 1, 2, 3), ages)
    homes.carers()
    homes.same(ab, cd)
    t, c = homes.config // 5, homes.config % 5
    homes.p(FLAG, t == 1)
    homes.p(STATED, INF_STATED[t])
    q = main_attr(homes, t >= 1)
    # the changed file's own shared attribution must be main's
    homes.sim.delete_arrays(CARED, period_(2016))
    same = np.array_equal(homes.back(homes.sim.calculate(CARED, 2016)), q)
    p = homes.back(homes.paid(csp, uc))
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
    2 another gives them an unlisted one with as many listed carers used;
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
    used = min(m[1] for m in ours)
    tag = 0
    for x in range(2):
        if p[x] and wanted[x] == 0:
            for m in found:
                if not m[0][x]:
                    tag = max(tag, 2 if m[1] >= used else 1)
    return tag


def named(job):
    layout, claims, ages, order, ab, cd, csp, uc = job
    homes = Homes(2016, layout, order, ages)
    homes.carers(claims)
    homes.same(ab, cd)
    t = homes.config // 5
    homes.p(FLAG, np.zeros((4, homes.n), bool))
    homes.p(STATED, NAM_STATED[t])
    homes.p("is_severely_disabled_for_carers_allowance", t > 0)
    homes.p(CARED, t > 0)
    p = homes.back(homes.paid(csp, uc))
    out = (p[0] * 1 + p[1] * 2 + (t[0] > 0) * 4 + (t[1] > 0) * 8).astype(np.uint8)
    tag = np.zeros(homes.n, np.uint8)
    c = homes.config % 5
    unl = ((c == 2) & (not csp)) | ((c == 3) & (not uc)) | ((c == 4) & (not uc) & (not csp))
    look = unl.any(0) & ((p[0] & (t[0] == 1)) | (p[1] & (t[1] == 1)))
    for i in np.flatnonzero(look):
        tag[i] = named_tag(tuple(int(v) for v in homes.config[:, i]), csp, uc, p[:, i], ab, cd)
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
    print("@@" + name + "@@" + json.dumps(data))


if __name__ == "__main__":
    mode, shard = sys.argv[1], int(sys.argv[2])
    start = time.time()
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
