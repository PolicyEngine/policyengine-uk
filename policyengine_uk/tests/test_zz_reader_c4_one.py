"""Throwaway reading test: one-family homes, and a few others."""

import hashlib, random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests import test_zz_reader_c4 as z

NAMES = (z.DED, z.HB, z.ELIG, *z.OTHER, "pension_credit", "household_benefits")


def one(i):
    r = random.Random(f"single-{i}")
    y = 2015 + i
    people, units, homes = {}, {}, {}
    for k in range(13):
        ids = [f"a{k}"] + ([f"p{k}"] if r.random() < 0.4 else [])
        rent = r.randrange(200000, 1300000) / 100
        for j, n in enumerate(ids):
            people[n] = dict(
                age={y: r.choice([75, 80, 40, 67])},
                is_household_head={y: j == 0},
                is_claimant_or_partner={y: True},
                is_liable_for_household_rent={y: True},
                employment_income={y: r.choice([0, 0, 9000])},
                self_employment_income={y: r.choice([0, 0, -2500])},
            )
        units[f"b{k}"] = dict(members=ids)
        if i % 3 and not (i % 3 == 2 and k == 5):
            units[f"b{k}"]["benunit_rent"] = {
                (y if k % 2 else f"month:{y}-01:12"): rent
            }
        if r.random() < 0.6:
            n = f"n{k}"
            people[n] = dict(
                age={y: 30},
                is_household_head={y: False},
                is_claimant_or_partner={y: k % 2 == 1},
                is_liable_for_household_rent={y: False},
                employment_income={y: r.choice([0, 9000])},
                self_employment_income={y: 0},
            )
            if k % 2:
                units[f"nb{k}"] = dict(members=[n])
            else:
                units[f"b{k}"]["members"] = ids + [n]
            ids = ids + [n]
        homes[f"h{k}"] = dict(
            members=ids,
            rent={y: rent},
            region={y: r.choice(z.REGIONS)},
            tenure_type={y: r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"])},
        )
    sim = z.build(dict(people=people, benunits=units, households=homes))
    d = hashlib.sha256()
    for n in NAMES:
        d.update(np.asarray(sim.calculate(n, y)).tobytes())
    hb = z.pence(sim, z.HB, y)
    return f"{y}: {d.hexdigest()[:16]} HB>0 in {sum(v > 0 for v in hb)}, sum {sum(hb)}, deductions {sum(z.pence(sim, z.DED, y))}"


def more():
    f = z.FORMS
    out = []
    y = 2026

    def show(tag, sim):
        out.append(f"{tag}: {[v / 100 for v in z.pence(sim, z.DED, y)]} HB {[v / 100 for v in z.pence(sim, z.HB, y)]}")

    for tag, rents in (
        ("full", [f["m12"](3000), f["m12"](9000)]),
        ("one missing", [None, f["2026"](12000)]),
    ):
        s = z.base(rents)
        sim = z.build(s)
        show(tag, sim)
        show(tag + " clone", sim.clone())
        ref = z.build(s, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-01-01.2040-12-31": 10000}})
        show(tag + " reform", ref)
        show(tag + " its baseline", ref.baseline)
        sim2 = z.build(s)
        show(tag + " next year from 2026 rent 2027", sim2)
        out[-1] += f" 2027: {[v / 100 for v in z.pence(sim2, z.DED, 2027)]}"
        with z.patch("policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=z.property_system().clone):
            again = Simulation(dataset=sim.dataset)
        show(tag + " rebuilt from its own dataset", again)
    three = z.base([f["2026"](12000), f["2026"](0)])
    for k in (1, 2):
        three["people"][f"x{k}"] = dict(three["people"]["sam0"])
        three["benunits"][f"x{k}"] = dict(members=[f"x{k}"])
        three["households"]["h0"]["members"].append(f"x{k}")
    show("three adults, one payer", z.build(three))
    for amounts in ((333.33 * 12, 666.66 * 12), (333.33 * 12, 666.67 * 12), (4000.01, 8000)):
        show(f"{amounts}", z.build(z.base([{"2026": a} for a in amounts])))
    return out


def work(i):
    try:
        return more() if i < 0 else [one(i)]
    except Exception as e:
        return [f"{i} {type(e).__name__}: {e}"[:300]]


def test_one():
    import multiprocessing as mp

    z.property_system()
    with mp.get_context("fork").Pool(4) as pool:
        got = pool.map(work, [-1, *range(16)], chunksize=1)
    pytest.fail("\n".join("Q  " + x for g in got for x in g), pytrace=False)
