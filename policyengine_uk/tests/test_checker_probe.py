"""Throwaway household checks."""

from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_employment_expenses import situation

BI = "gov.contrib.ubi_center.basic_income"
SPAN = "2024-01-01.2030-12-31"


def test_basic_income():
    lines = []
    for taxed, tested in ((False, False), (True, False), (True, True)):
        for amount in (0, 38.46):
            for report in (-1, 800):
                s = situation({"w": {"age": 40, "employment_income": 17_570, "weekly_hours": 25, "employment_income_tax_paid": report}}, year=2026, benunit={"would_claim_uc": False})
                s["households"]["household"]["local_authority"] = {2026: "MERTON"}
                sim = Simulation(situation=s, reform={f"{BI}.amount.flat": {SPAN: amount}, f"{BI}.interactions.include_in_taxable_income": {SPAN: taxed}, f"{BI}.interactions.include_in_means_tests": {SPAN: tested}})
                v = [float(sim.calculate(n, 2026)[0]) for n in ("basic_income", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income")]
                lines.append(f"taxed={taxed} tested={tested} report={report}: " + " ".join(f"{x:.2f}" for x in v))
    raise AssertionError("PROBE " + "\nPROBE ".join(lines))
