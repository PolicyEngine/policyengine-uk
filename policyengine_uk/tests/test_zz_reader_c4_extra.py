"""Throwaway reading test: prints a packed table, never for merging."""

import hashlib
import warnings

import numpy as np
import pytest

from policyengine_uk.tests import test_zz_reader_c4 as z
from policyengine_uk.tests.test_claimant_rent import property_system

Y = 2026


def person(age=75, **v):
    return {k: {Y: x} for k, x in dict(age=age, is_claimant_or_partner=True, **v).items()}


def home(rents, *, bill=12000, head_liable=True, son=False, extra=None):
    people, units = {}, {}
    for k, r in enumerate(rents):
        people[f"t{k}"] = person(
            is_household_head=k == 0,
            is_liable_for_household_rent=head_liable or k > 0,
        )
        units[f"b{k}"] = dict(members=[f"t{k}"])
        if r is not None:
            units[f"b{k}"]["benunit_rent"] = {Y: r}
    people["sam"] = person(30, is_household_head=False, is_liable_for_household_rent=False)
    if son:
        people["sam"]["is_claimant_or_partner"] = {Y: False}
        units["b0"]["members"].append("sam")
    else:
        units["s"] = dict(members=["sam"])
    s = dict(
        people=people,
        benunits=units,
        households=dict(
            h=dict(members=list(people), rent={Y: bill}, tenure_type={Y: "RENT_FROM_COUNCIL"})
        ),
    )
    if extra:
        extra(s)
    return s


def show(sim, y=Y):
    return [z.pence(sim, v, y) for v in (z.DED, z.HB, z.ELIG)]


def commercial(s):
    s["people"]["l"] = person(
        30,
        is_household_head=False,
        is_liable_for_household_rent=False,
        rent_paid_as_lodger=2000,
        householder_rent_agreement_type="COMMERCIAL",
    )
    s["benunits"]["l"] = dict(members=["l"])
    s["households"]["h"]["members"].append("l")


def named():
    out = {}

    def add(name, f):
        try:
            out[name] = f()
        except Exception as e:
            out[name] = f"{type(e).__name__}: {e}"[:140]

    b = z.build
    add("near miss", lambda: show(b(home([3000, 8999.98]))))
    add("exact", lambda: show(b(home([3000, 9000]))))
    add("head not liable", lambda: show(b(home([None, 3000, 9000], head_liable=False))))
    add("head not liable 0", lambda: show(b(home([0, 3000, 9000], head_liable=False))))
    add("head not liable+lodger", lambda: show(b(home([None, 3000, 9000], head_liable=False, extra=commercial))))
    add("head not liable 0+lodger", lambda: show(b(home([0, 3000, 9000], head_liable=False, extra=commercial))))
    add("adult son in head family", lambda: show(b(home([3000, 9000], son=True))))
    add("next year", lambda: show(b(home([3000, 9000])), 2027))
    add("next year equal", lambda: show(b(home([6000, 6000])), 2027))
    add("three thirds", lambda: show(b(home([4000, 4000, 4000]))))
    add("pence thirds", lambda: show(b(home([3333.33, 3333.33, 3333.34], bill=10000))))

    def two_homes():
        y = {Y: 9000}
        return dict(
            people={
                "a": person(is_liable_for_household_rent=True),
                "b": person(is_liable_for_household_rent=True),
            },
            benunits={"a": dict(members=["a"], benunit_rent={Y: 3000}), "b": dict(members=["b"])},
            households={
                "a": dict(members=["a"], rent={Y: 3000}, tenure_type={Y: "RENT_FROM_COUNCIL"}),
                "b": dict(members=["b"], rent=y, tenure_type={Y: "RENT_FROM_COUNCIL"}),
            },
        )

    add("3350", lambda: show(b(two_homes())))

    def later(first, values, how="set"):
        sim = b(home(first))
        if how == "calc first":
            sim.calculate(z.HB, Y)
        if how == "clone":
            sim = sim.clone()
        if how == "branch":
            sim = sim.get_branch("x")
        sim.set_input("benunit_rent", Y, np.array(values, dtype=np.float32))
        return show(sim)

    for how in ("set", "calc first", "clone", "branch"):
        add(f"later none {how}", lambda: later([None, None], [3000, 9000, 0], how))
        add(f"later part {how}", lambda: later([3000, None], [2300, 9700, 0], how))
        add(f"later incomplete {how}", lambda: later([3000, 9000], [3000, 0, 0], how))
    def keep(how):
        sim = b(home([3000, None]))
        sim = sim.clone() if how == "clone" else sim.get_branch("x")
        return show(sim)

    add("omission kept in clone", lambda: keep("clone"))
    add("omission kept in branch", lambda: keep("branch"))

    def baseline():
        sim = b(home([3000, 9000]), z.REFORM)
        return [show(sim), show(sim.baseline)]

    add("reform and baseline", baseline)
    return out


def run_private(i):
    h = z.draw(i)
    h["tenure"] = "RENT_PRIVATELY"
    y = h["year"]
    try:
        sim = z.build(z.situation(h), z.REFORM if h["reform"] else None)
        out = [z.pence(sim, z.DED, y), z.pence(sim, z.HB, y), z.pence(sim, z.CHARGE, y)]
        out[2] = [round(v / 52) for v in out[2] if v]
        rest = [z.pence(sim, v, y) for v in (z.ELIG, *z.OTHER[:2])]
        out.append(hashlib.sha256(repr(rest).encode()).hexdigest()[:6])
        out.append(0)
        return i, out
    except Exception as e:
        return i, f"{type(e).__name__}: {e}"[:150]


def test_extra():
    import multiprocessing as mp

    warnings.simplefilter("ignore")
    property_system()
    out = named()
    with mp.get_context("fork").Pool(3, maxtasksperchild=40) as pool:
        for k, v in pool.imap_unordered(run_private, range(600, 740), chunksize=2):
            out[f"p{k}"] = v
    pytest.fail(z.pack(out), pytrace=False)
