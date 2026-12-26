"""Throwaway, not for merging: reforms of parameters and rewritten formulas over made-up homes with students."""
import sys
from pathlib import Path
import numpy as np
import pytest
from policyengine_core.reforms import Reform
sys.path.insert(0, str(Path(__file__).parent))
import test_zz_last_3511 as T

W, S = "gov.dwp.universal_credit", "gov.local_authorities"
LIST = "gov.dwp.universal_credit.means_test.income_definitions.unearned"
PARAMS = {
    "uctaper40": (2026, {W + ".means_test.reduction_rate": .4}),
    "uctaper0": (2026, {W + ".means_test.reduction_rate": 0}),
    "ucdis200": (2026, {W + ".means_test.student_income_disregard": 200.555}),
    "ucdis0": (2026, {W + ".means_test.student_income_disregard": 0}),
    "scot40": (2026, {S + ".scotland.council_tax_reduction.means_test.student_income_disregard_without_universal_credit": 40}),
    "costs0": (2026, {S + ".council_tax_reduction.income_disregards.student_income.travel_costs": 0, S + ".council_tax_reduction.income_disregards.student_income.books_and_equipment": 0}),
    "loan30": (2026, {S + ".council_tax_reduction.income_disregards.student_income.loan": 30, S + ".council_tax_reduction.income_disregards.student_income.combined_limit": 60}),
    "limit5": (2026, {S + ".council_tax_reduction.income_disregards.student_income.combined_limit": 5}),
    "ctr50": (2026, {S + f".{x}.council_tax_reduction.means_test.withdrawal_rate": .5 for x in ("scotland", "wales", "merton", "newham")}),
    "ctr0": (2026, {S + f".{x}.council_tax_reduction.means_test.withdrawal_rate": 0 for x in ("scotland", "wales", "merton", "newham")}),
    "support60": (2026, {S + f".{x}.council_tax_reduction.maximum_support_rate": .6 for x in ("scotland", "wales", "merton", "kingston_upon_thames")}),
    "scotearly": (2020, {S + ".scotland.council_tax_reduction.working_age.in_effect": True}),
    "scotearly15": (2015, {S + ".scotland.council_tax_reduction.working_age.in_effect": True}),
    "scotlate": (2026, {S + ".scotland.council_tax_reduction.working_age.in_effect": False}),
    "penny10": (2026, {W + ".deductions.minimum_payable": 10}),
    "sa0": (2026, {W + f".standard_allowance.amount.{x}": 0 for x in ("SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD")}),
    "sa1000": (2026, {W + f".standard_allowance.amount.{x}": 1000 for x in ("SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD")}),
    "nolist": (2026, {LIST: ["carers_allowance", "jsa_contrib", "esa_contrib", "private_pension_income", "state_pension"]}),
    "ubi": (2026, {"gov.contrib.ubi_center.basic_income.amount.flat": 2000}),
    "noct": (2026, {"gov.contrib.abolish_council_tax": True}),
}
OUT = ["universal_credit", "uc_deductions", "uc_benefit_cap_reduction_after_floor", T.CTR, "merton_council_tax_reduction", "newham_council_tax_reduction", "oxford_council_tax_reduction",
       "council_tax_reduction", "council_tax_reduction_working_age_student_income", "student_income_ends_uc_award", "household_net_income"]


@pytest.mark.parametrize("name", PARAMS)
def test_params(name):
    year, change = PARAMS[name]
    ref = {k: {f"{year}-01-01.{year}-12-31" if False else f"{year}": v} for k, v in change.items()}
    homes = T.draw(year, 132, 3)
    note = []
    try:
        plain = T.build(homes, year, "none", reform=ref)
        [plain.calculate(v, year) for v in OUT[:7]]
    except Exception as e:
        pytest.fail(f"{name} MAIN-LIKE ERROR {type(e).__name__} {str(e)[:200]}")
    try:
        sim = T.build(homes, year, "all", reform=ref)
        got = {v: np.array(sim.calculate(v, year), float) for v in OUT}
    except Exception as e:
        pytest.fail(f"{name} STUDENT ERROR {type(e).__name__} {str(e)[:300]}")
    s0, sN = T.build(homes, year, "others", reform=ref), T.build(homes, year, "others", claim=False, reform=ref)
    law, b = T.oracle(homes, year, s0, sN), T.heads(homes)
    f1 = np.array(sim.calculate("forgoes_universal_credit_for_tax_free_childcare", year))[b]
    ctr0 = np.array(s0.calculate(T.CTR, year), float)[b]
    n = m = off = offc = 0
    for h, (lu, lc, a, c, flags, kind, scheme) in enumerate(law):
        if f1[h] or "f" in flags:
            continue
        n += 1
        if abs(got["universal_credit"][b[h]] - lu) > .06:
            off += 1
            note.append(f"UC h{h} {homes[h][1]} {kind}{flags} law {lu:.2f} new {got['universal_credit'][b[h]]:.2f}")
        if scheme and a and c:
            m += 1
            new = got[T.CTR][b[h]]
            if abs(new - lc) > .3:
                offc += 1
                note.append(f"CTR h{h} {homes[h][1]} {kind}{flags} law {lc:.2f} new {new:.2f} noapp {ctr0[h]:.2f}")
    bad = [v for v, x in got.items() if not np.isfinite(x).all()]
    pytest.fail(f"{name} {year}: uc {off}/{n} ctr {offc}/{m} nonfinite {bad}\n" + "\n".join(note[:3]))


def tree():
    root = Path(T.__file__).parents[1] / "variables/gov"
    names = []
    for d in ("dwp/universal_credit", "local_authorities/council_tax_reduction", "local_authorities/merton", "local_authorities/oxford", "local_authorities/newham"):
        names += [f.stem for f in sorted((root / d).rglob("*.py")) if not f.stem.startswith("_") and f.stem != "config"]
    names += ["housing_benefit", "tax_free_childcare", "child_benefit", "council_tax", "council_tax_less_benefit"]
    return names


@pytest.mark.parametrize("mode", ["neutral", "hundred"])
@pytest.mark.parametrize("part", range(12))
def test_formulas(part, mode):
    homes = T.draw(2026, 22, 9)
    out, done = [], 0
    for name in tree()[part::12]:
        class change(Reform):
            def apply(self):
                v = self.get_variable(name)
                if v is None:
                    return
                if mode == "neutral":
                    self.neutralize_variable(name)
                else:
                    kind = v.value_type
                    if kind not in (float, int, bool) or not v.formulas:
                        return
                    self.update_variable(type(name, (type(v),), {"formula": lambda pop, period, parameters: np.full(pop.count, 100 if kind is not bool else True)}))
        def run(student):
            try:
                sim = T.build(homes, 2026, student, reform=change)
                bad = [v for v in OUT[:7] + OUT[7:8] if not np.isfinite(np.array(sim.calculate(v, 2026), float)).all()]
                return "nonfinite " + ",".join(bad) if bad else ""
            except Exception as e:
                return f"{type(e).__name__} {str(e)[:120]}"
        done += 1
        b = run("all")
        if b:
            a = run("none")
            out.append(f"{name} {mode}: student [{b}] none [{a}]")
    pytest.fail(f"{mode} part {part}: {done} variables\n" + "\n".join(out[:12]))
