"""Throwaway: made-up homes, the change against the code before it."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Simulation

BASE = "3a921360291add33bb296686cd706234c2759d24"
RENT = "gov.contrib.policyengine.economy.rent"
CHANGED = """gov/dwp/housing_benefit/housing_benefit_eligible_rent.py
gov/dwp/legacy_benefits_home_letting_income.py
gov/hmrc/sdlt_on_residential_property_rent.py
gov/revenue_scotland/lbtt_on_residential_property_rent.py
gov/wra/ltt_on_residential_property_rent.py
household/consumption/benunit_rent.py
household/consumption/family_rent.py
household/consumption/housing_costs.py
household/consumption/personal_rent.py
household/income/_householder_rent.py
household/income/hbai_household_net_income_ahc.py
household/income/pays_rent_to_householder.py
household/income/rent_from_boarders_and_lodgers.py""".split()
REGIONS = ["NORTH_EAST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def draw(seed, n, year, entered=None):
    """n homes. With ``entered``, every rent is entered that much higher."""
    rng = np.random.default_rng(seed)
    m = 1 if entered is None else 1 + entered

    def money(p, low, high):
        x = round(float(rng.uniform(low, high)), 2)
        return x if rng.random() < p else 0.0

    people, benunits, households = {}, {}, {}

    def add(name, h, **inputs):
        people[f"{name}_{h}"] = {k: {year: v} for k, v in inputs.items()}
        households[f"h_{h}"]["members"].append(f"{name}_{h}")
        return f"{name}_{h}"

    for h in range(n):
        tenure = str(
            rng.choice(
                [
                    "RENT_FROM_COUNCIL",
                    "RENT_FROM_HA",
                    "RENT_PRIVATELY",
                    "OWNED_WITH_MORTGAGE",
                    "OWNED_OUTRIGHT",
                ],
                p=[0.3, 0.15, 0.3, 0.15, 0.1],
            )
        )
        renter = tenure.startswith("RENT")
        rent = money(0.95, 2_000, 20_000) if renter else 0.0
        households[f"h_{h}"] = {
            "members": [],
            "rent": {year: rent * m},
            "tenure_type": {year: tenure},
            "region": {year: str(rng.choice(REGIONS))},
            "council_tax": {year: money(0.9, 700, 3_000)},
            "mortgage_interest_repayment": {
                year: 0.0 if tenure != "OWNED_WITH_MORTGAGE" else money(1, 500, 9_000)
            },
            "water_and_sewerage_charges": {year: money(0.8, 100, 600)},
        }
        pensioner = rng.random() < 0.3
        head = dict(
            age=int(rng.integers(68, 90) if pensioner else rng.integers(20, 64)),
            is_household_head=True,
            employment_income=0.0 if pensioner else money(0.6, 1_000, 45_000),
            state_pension_reported=money(1, 5_000, 11_000) if pensioner else 0.0,
            private_pension_income=money(0.5, 500, 9_000) if pensioner else 0.0,
            savings_interest_income=money(0.3, 1, 900),
            rent_paid_as_boarder=0.0,
            rent_paid_as_lodger=0.0,
        )
        first = [add("head", h, **head)]
        if rng.random() < 0.45:
            first.append(
                add(
                    "partner",
                    h,
                    **{
                        **head,
                        "age": head["age"] + int(rng.integers(-2, 3)),
                        "is_household_head": False,
                        "employment_income": 0.0
                        if pensioner
                        else money(0.5, 1_000, 30_000),
                    },
                )
            )
        for c in range(int(rng.integers(0, 4)) if not pensioner else 0):
            first.append(
                add(
                    f"child{c}",
                    h,
                    age=int(rng.integers(0, 16)),
                    is_household_head=False,
                    employment_income=0.0,
                    state_pension_reported=0.0,
                    private_pension_income=0.0,
                    savings_interest_income=0.0,
                    rent_paid_as_boarder=0.0,
                    rent_paid_as_lodger=0.0,
                )
            )
        uc = bool(rng.random() < 0.7)

        def family(members):
            return {
                "members": members,
                "would_claim_uc": {year: uc},
                "would_claim_housing_benefit": {year: not uc or pensioner},
                "would_claim_pc": {year: True},
            }

        benunits[f"f_{h}_0"] = family(first)
        for k in range(int(rng.choice([0, 1, 2], p=[0.55, 0.3, 0.15]))):
            kind = str(rng.choice(["child", "lodger", "boarder", "sharer"]))
            pays = money(1, 500, 9_000) * m
            other = add(
                f"other{k}",
                h,
                age=int(rng.integers(19, 60)),
                is_household_head=False,
                employment_income=money(0.6, 1_000, 30_000),
                state_pension_reported=0.0,
                private_pension_income=0.0,
                savings_interest_income=0.0,
                rent_paid_as_boarder=pays if kind == "boarder" else 0.0,
                rent_paid_as_lodger=pays if kind == "lodger" else 0.0,
            )
            benunits[f"f_{h}_{k + 1}"] = {
                **family([other]),
                "liable_for_share_of_household_rent": {
                    year: bool(kind == "sharer" and renter)
                },
            }
    if any("liable_for_share_of_household_rent" in f for f in benunits.values()):
        for f in benunits.values():
            f.setdefault("liable_for_share_of_household_rent", {year: False})
    return {"people": people, "benunits": benunits, "households": households}


def everything(year, zero, out):
    """Every variable of 80 homes, as bytes."""
    sim = Simulation(
        situation=draw(3620 + year, 80, year),
        reform={RENT: {str(year): 0.0}} if zero else None,
    )
    found = {}
    for name in sorted(sim.tax_benefit_system.variables):
        if name == "rent_after_contributed_change":
            continue
        try:
            value = sim.calculate(name, year)
        except Exception as error:
            found[name] = np.array([f"error {type(error).__name__}"])
            continue
        value = np.asarray(value)
        found[name] = value.astype(str) if value.dtype == object else value
    np.savez(out, **found)


@pytest.mark.parametrize("year", [2016, 2020, 2023, 2026, 2029])
def test_nothing_moves_at_zero(year, tmp_path):
    root = Path(__file__).parents[2]
    subprocess.run(
        ["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=True, cwd=root
    )
    shutil.copytree(root / "policyengine_uk", tmp_path / "old/policyengine_uk")
    old = tmp_path / "old/policyengine_uk"
    for name in CHANGED:
        path = f"policyengine_uk/variables/{name}"
        text = subprocess.run(
            ["git", "show", f"{BASE}:{path}"], check=True, cwd=root, capture_output=True
        ).stdout
        assert text != (root / path).read_bytes(), path
        (tmp_path / "old" / path).write_bytes(text)
    (old / "variables/household/consumption/rent_after_contributed_change.py").unlink()
    (old / "utils/contributed_rent.py").unlink()
    results = {}
    for label, where, zero in (
        ("old", tmp_path / "old", 0),
        ("none", root, 0),
        ("zero", root, 1),
    ):
        out = tmp_path / f"{label}.npz"
        code = (
            "import policyengine_uk, sys; from pathlib import Path; "
            f"assert Path(policyengine_uk.__file__).is_relative_to({str(where)!r}); "
            "from policyengine_uk.tests.test_zz_drawn import everything; "
            f"everything({year}, {zero}, {str(out)!r})"
        )
        subprocess.run(
            [sys.executable, "-c", code],
            check=True,
            cwd=where,
            env={**os.environ, "PYTHONPATH": str(where)},
        )
        with np.load(out) as f:
            results[label] = {k: f[k] for k in f.files}
    report = []
    before = results["old"]
    for label in ("none", "zero"):
        now = results[label]
        assert now.keys() == before.keys()
        moved = [
            k
            for k in before
            if before[k].dtype != now[k].dtype or before[k].tobytes() != now[k].tobytes()
        ]
        errors = [k for k in before if before[k].dtype.kind == "U" and before[k][0][:5] == "error"]
        report.append(
            f"{year} {label}: {len(before)} variables, {len(errors)} not calculated "
            f"{errors[:6]}, moved {len(moved)} {moved[:8]}; "
            f"rents above 0: {int((before['rent'] > 0).sum())}, "
            f"on UC {int((before['universal_credit'] > 0).sum())}, "
            f"on HB {int((before['housing_benefit'] > 0).sum())}, "
            f"lodgers {int((before['rent_from_boarders_and_lodgers'] > 0).sum())}"
        )
    pytest.fail("RESULT " + " | ".join(report), pytrace=False)


COMPARED = (
    "uc_eligible_rent housing_benefit_eligible_rent housing_benefit universal_credit "
    "pension_credit council_tax_benefit income_tax benefit_cap_reduction housing_costs "
    "housing_benefit_non_dep_deductions uc_non_dep_deductions rent_from_boarders_and_lodgers "
    "household_benefits household_tax household_net_income household_net_income_ahc "
    "hbai_household_net_income_ahc benunit_rent personal_rent family_rent"
).split()


@pytest.mark.parametrize("rate", [0.1, -0.2])
@pytest.mark.parametrize("year", [2016, 2020, 2023, 2026, 2029])
def test_a_percentage_equals_entering_the_rents(year, rate):
    n = 80
    reformed = Simulation(
        situation=draw(99 + year, n, year), reform={RENT: {str(year): rate}}
    )
    entered = Simulation(situation=draw(99 + year, n, year, rate))
    recorded = Simulation(situation=draw(99 + year, n, year))
    gaps, moved = {}, 0
    for name in COMPARED:
        a, b, c = (
            np.asarray(s.calculate(name, year), dtype=float)
            for s in (reformed, entered, recorded)
        )
        gaps[name] = float(np.abs(a - b).max())
        if name == "household_net_income_ahc":
            moved = int((np.abs(a - c) > 0.01).sum())
    worst = sorted(gaps.items(), key=lambda x: -x[1])[:3]
    pytest.fail(
        f"RESULT {year} {rate}: {n} homes, {moved} moved after housing costs, "
        f"largest gaps {worst}",
        pytrace=False,
    )


@pytest.mark.parametrize("name", ["personal_rent", "benunit_rent"])
def test_alone_and_together(name):
    """Each home alone gives what it gives beside the others."""
    from policyengine_uk.tests.test_contributed_rent_increase import (
        neutralize,
        reform_of,
        replace,
    )

    year, n = 2026, 12
    whole = draw(7, n, year)
    report = []
    for alter in (replace, neutralize, None):
        reform = reform_of(-0.5, alter(name) if alter else lambda system: None)
        together = Simulation(situation=whole, reform=reform)
        worst = 0
        for h in range(n):
            tail = f"_{h}"
            part = {
                "people": {k: v for k, v in whole["people"].items() if k.endswith(tail)},
                "benunits": {
                    k: v for k, v in whole["benunits"].items() if k.startswith(f"f{tail}_")
                },
                "households": {f"h{tail}": whole["households"][f"h{tail}"]},
            }
            alone = Simulation(situation=part, reform=reform)
            families = [i for i, k in enumerate(whole["benunits"]) if k in part["benunits"]]
            for variable in ("uc_eligible_rent", "housing_benefit_eligible_rent",
                             "universal_credit", "housing_benefit", "council_tax_benefit"):
                a = np.asarray(alone.calculate(variable, year), dtype=float)
                b = np.asarray(together.calculate(variable, year), dtype=float)[families]
                worst = max(worst, float(np.abs(a - b).max()))
        report.append(f"{alter.__name__ if alter else 'percentage only'} {worst}")
    pytest.fail(f"RESULT {name}: largest gap, alone against together: {report}", pytrace=False)
