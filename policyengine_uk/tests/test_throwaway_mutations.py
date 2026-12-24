"""Throwaway: change the three lists in place and run the list test each time."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
V = ROOT / "policyengine_uk/variables/household/income"
FILES = {
    "I": V / "hbai_household_net_income.py",
    "B": V / "hbai_benefits.py",
    "H": ROOT / "policyengine_uk/programs.yaml",
}
TEST = "policyengine_uk/tests/code_health/test_hbai_income_lists.py"
OLD = "policyengine_uk/tests/throwaway_old_lists.py"
TERM = "budget_terms:\n  - variable: {}\n    name: Made up\n    budget: benefit\n    kind: reform_measure\n"


def swap(s, a, b):
    assert a in s, a
    return s.replace(a, b, 1)


def put(s, which, name):
    if which == "H":
        s = swap(s, "budget_terms:\n", TERM.format(name))
        return swap(s, "\n    - child_benefit\n", f"\n    - child_benefit\n    - {name}\n")
    return swap(s, '"child_benefit",\n', f'"child_benefit",\n        "{name}",\n')


def drop(s, which, name):
    assert which != "H"
    return swap(s, f'"{name}",\n', "\n")


CASES = [
    # (label, change, lists, payment, does the earlier test miss it)
    ("discount in hbai_benefits only", put, "B", "warm_home_discount", True),
    ("income only", put, "I", "student_payments", False),
    ("hbai_benefits only", put, "B", "student_payments", False),
    ("household_benefits only", put, "H", "student_payments", False),
    ("income and hbai_benefits", put, "IB", "student_payments", False),
    ("income and household_benefits", put, "IH", "student_payments", False),
    ("hbai_benefits and household_benefits", put, "BH", "student_payments", False),
    ("all three", put, "IBH", "student_payments", True),
    ("pay in hbai_benefits", put, "B", "employment_income", True),
    ("rebate in hbai_benefits", put, "B", "energy_bills_rebate", False),
    ("childcare grant in income", put, "I", "childcare_grant", False),
    ("Scottish cash in income", put, "I", "child_winter_heating_payment", False),
    ("repeated in income", put, "I", "pip", True),
    ("repeated in hbai_benefits", put, "B", "pip", True),
    ("basic income off income", drop, "I", "basic_income", False),
    ("grant off hbai_benefits", drop, "B", "travel_grant", False),
    ("off income and hbai_benefits", drop, "IB", "sda", False),
]


def run(path):
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", path],
        cwd=ROOT, capture_output=True, text=True,
    )
    return r.returncode, [l for l in r.stdout.splitlines() if l.startswith("FAILED")]


def test_mutations():
    kept = {k: f.read_text() for k, f in FILES.items()}
    wrong, lines = [], []
    try:
        assert run(TEST)[0] == 0 and run(OLD)[0] == 0
        for label, change, lists, payment, old_misses in CASES:
            for k in lists:
                FILES[k].write_text(change(kept[k], k, payment))
            (new, why), (old, _) = run(TEST), run(OLD)
            for k in lists:
                FILES[k].write_text(kept[k])
            lines.append(f"{label}: {payment}: now {new} {why}; earlier test {old}")
            if new != 1 or (old == 0) != old_misses:
                wrong.append(lines[-1])
    finally:
        for k, f in FILES.items():
            f.write_text(kept[k])
    assert not wrong, "\n".join(wrong)
