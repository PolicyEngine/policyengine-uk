import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_debug():
    from zz_homes import homes
    from policyengine_uk import Simulation
    lines = []
    want = [(2025, "CARDIFF", "adult with all"), (2025, "CARDIFF", "claiming family's school leaver"), (2025, "NEWHAM", "one family"), (2026, "CARDIFF", "adult with all")]
    seen = set()
    for h in homes():
        key = (h["year"], h["council"], h["kind"])
        if key not in want or key in seen:
            continue
        seen.add(key)
        y = h["year"]
        d = lambda f: {k: v if k == "members" else {str(y): v} for k, v in f.items() if k != "council_tax_liable_only_as_spouse"}
        sim = Simulation(situation=dict(people={k: d(v) for k, v in h["people"].items()}, benunits={k: d(v) for k, v in h["units"].items()}, households={"h": d(h["home"])}))
        lines.append(f"== {key} pay {h['pay']} hand {h['expected']}")
        for v in ("simulated_council_tax_reduction_benunit council_tax_reduction_claimant_benunit council_tax_reduction_joint_liability_share council_tax_reduction_non_dep_deductions council_tax_reduction_applicable_income council_tax_reduction_applicable_amount council_tax_reduction_maximum_eligible_liability council_tax_reduction_assessable_capital council_tax_reduction_individual_non_dep_deduction_eligible council_tax_reduction_individual_non_dep_deduction would_claim_council_tax_reduction council_tax_reduction_pensioner council_tax_reduction_relevant_income_based_benefit universal_credit housing_benefit jsa_income income_support pension_credit").split():
            try:
                lines.append(f"{v}: {np.asarray(sim.calculate(v, y)).tolist()}")
            except Exception as e:
                lines.append(f"{v}: {type(e).__name__} {str(e)[:80]}")
    pytest.fail("\n".join(lines), pytrace=False)
