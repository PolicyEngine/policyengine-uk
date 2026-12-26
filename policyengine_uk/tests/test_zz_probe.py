"""Throwaway: every payment that an award opens or closes, on unusual homes."""
import random
import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation

KNOWN = """universal_credit council_tax uc_ hbai_ net_income poverty household_benefits gross_income gov_ scp scottish_child_payment best_start
tax_free_childcare benefit_cap housing_benefit northern_ireland_energy targeted_childcare pawhp budget_change marginal behav relative_ cliff decile""".split()


def test_what_an_award_moves():
    drawn = homes(1200, 8)
    rng = random.Random(3)
    for i, (people, units, home) in enumerate(drawn):
        a = people[f"a{i}"]
        k = i % 6
        if k == 0:
            a.update(esa_income_reported=4000, pip_dl_category="STANDARD", employment_income=0, weekly_hours=0)
            units[f"b{i}"]["would_claim_uc"] = False
        if k == 1:
            a.update(income_support_reported=3000, pip_dl_category="ENHANCED", employment_income=0, weekly_hours=0)
            units[f"b{i}"]["would_claim_uc"] = False
        if k == 2:
            a.update(current_education="TERTIARY", age=rng.randrange(19, 40))
        if k == 3:
            a.update(current_education="POST_SECONDARY", age=19)
        if k == 4:
            a.update(age=rng.randrange(67, 85), aa_category="HIGHER", employment_income=0, weekly_hours=0, state_pension_reported=6000)
            units[f"b{i}"]["would_claim_uc"] = False
        if k in (0, 1, 4) and f"g{i}" not in people:
            people[f"g{i}"] = {"age": 30, "employment_income": 9000, "weekly_hours": 16, "pip_dl_category": "STANDARD",
                               "uc_has_regular_and_substantial_caring_responsibilities": True}
            units[f"g_unit{i}"] = {"members": [f"g{i}"], "would_claim_uc": True}
            home["members"] = list(people)
    sims = []
    for value in (0, 240):
        extra = {
            name: {"universal_credit": value, "universal_credit_pre_benefit_cap": value}
            for _, units, _ in drawn for name in units if units[name]["would_claim_uc"]
        }
        sims.append(Simulation(situation=situation(drawn, extra=extra)))
    out, failed = [], []
    for name, variable in sims[0].tax_benefit_system.variables.items():
        if variable.definition_period != "year" or any(s in name for s in KNOWN):
            continue
        try:
            a, b = [np.asarray(s.calculate(name, 2021)) for s in sims]
        except Exception as e:
            failed.append(name)
            continue
        moved = a != b
        if moved.any():
            try:
                size = np.abs(b.astype(float) - a.astype(float)).max()
            except Exception:
                size = -1
            out.append(f"{name}:{int(moved.sum())}:{size:.0f}")
    text = " ".join(out)
    raise AssertionError("\n".join(["moved", str(failed[:9])] + [text[i:i + 360] for i in range(0, len(text), 360)]))
