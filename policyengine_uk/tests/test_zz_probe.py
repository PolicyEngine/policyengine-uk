"""Throwaway: every value that moves when a family has an award and when not."""
import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation

SKIP = ("marginal_tax_rate", "_decile", "behav", "relative_", "cliff")


def test_what_an_award_moves():
    drawn = homes(1500, 7)
    sims = []
    for value in (0, 240):
        extra = {
            name: {"universal_credit": value, "universal_credit_pre_benefit_cap": value}
            for _, units, _ in drawn
            for name in units
            if units[name]["would_claim_uc"]
        }
        sims.append(Simulation(situation=situation(drawn, extra=extra)))
    system = sims[0].tax_benefit_system
    out, failed = [], []
    for name, variable in system.variables.items():
        if variable.definition_period != "year" or any(s in name for s in SKIP):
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
    lines = [text[i:i + 360] for i in range(0, len(text), 360)]
    print("FAILEDTO", len(failed), failed[:12])
    raise AssertionError("\n".join(["moved"] + lines))
