"""Throwaway table for a reading of #3291. Not for merging."""
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import YEAR_SPECIFIC_INPUTS
from policyengine_uk.system import system

CONF = "uc_is_in_pregnancy_or_post_confinement_period"
SHOW = ["universal_credit", "scottish_child_payment", "council_tax_benefit", "household_net_income"]


def f(x):
    return "/".join(f"{float(v):.2f}" for v in x)


def home(y, region, folk, rent, ct):
    people = {f"p{i}": {k: (v if isinstance(v, dict) else {y: v}) for k, v in p.items()} for i, p in enumerate(folk)}
    m = list(people)
    return {"people": people, "benunits": {"b": {"members": m, "would_claim_uc": {y: True}}},
            "households": {"h": {"members": m, "region": {y: region}, "rent": {y: rent}, "council_tax": {y: ct}}}}


T = dict(age=40, self_employment_income=7000, hours_worked=1900, employment_status="FT_SELF_EMPLOYED")


@pytest.mark.parametrize("y", [2018, 2019, 2020, 2021, 2023])
def test_dataset(y):
    out = []
    for region in ("WALES", "SCOTLAND"):
        try:
            d = UKSingleYearDataset(
                person=pd.DataFrame({"person_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2], "age": [40, 40],
                                     "self_employment_income": [7000.0, 7000.0], "hours_worked": [1900.0] * 2, "employment_status": ["FT_SELF_EMPLOYED"] * 2, CONF: [True, False]}),
                benunit=pd.DataFrame({"benunit_id": [1, 2], "would_claim_uc": [True, True]}),
                household=pd.DataFrame({"household_id": [1, 2], "household_weight": [1.0, 1.0], "region": [region] * 2, "tenure_type": ["RENT_PRIVATELY"] * 2, "rent": [6000.0] * 2, "council_tax": [1500.0] * 2}),
                fiscal_year=y)
            sim = Simulation(dataset=d)
            for z in range(y, y + 5):
                out.append(f"{region[:2]}{z} flag {[int(v) for v in sim.calculate(CONF, z)]} uc {f(sim.calculate('universal_credit', z))}")
        except Exception as e:
            out.append(f"{region} {type(e).__name__} {str(e)[:120]}")
    pytest.fail(f"DS{y} " + " ; ".join(out), pytrace=False)


def test_core_dataset():
    class Family(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return {"person_id": {2019: [1, 2]}, "person_benunit_id": {2019: [1, 2]}, "person_household_id": {2019: [1, 2]}, "benunit_id": {2019: [1, 2]},
                    "household_id": {2019: [1, 2]}, "household_weight": {2019: [1.0, 1.0]}, "region": {2019: ["WALES"] * 2}, "council_tax": {2019: [1500, 1500]},
                    "rent": {2019: [6000, 6000]}, "tenure_type": {2019: ["RENT_PRIVATELY"] * 2}, "age": {2019: [40, 40]}, "self_employment_income": {2019: [7000, 7000]},
                    "hours_worked": {2019: [1900, 1900]}, "employment_status": {2019: ["FT_SELF_EMPLOYED"] * 2}, "would_claim_uc": {2019: [True, True]}, CONF: {2019: [True, False]}}

    try:
        sim = Simulation(dataset=Family())
        t = " ; ".join(f"{z} flag {[int(v) for v in sim.calculate(CONF, z)]} uc {f(sim.calculate('universal_credit', z))}" for z in range(2019, 2024))
    except Exception as e:
        t = f"{type(e).__name__} {str(e)[:200]}"
    pytest.fail("CORE " + t, pytrace=False)


FLAGS = {"month2019-05": {"2019-05": True}, "span2018:3": {"year:2018:3": True}, "span2018:5": {"year:2018:5": True}, "T18F19": {2018: True, 2019: False},
         "T18F20": {2018: True, 2020: False}, "T20F21": {2020: True, 2021: False}, "month2020-09": {"2020-09": True}, "month2021-06": {"2021-06": True}, "T19T22": {2019: True, 2022: True}}


def test_forms():
    lines = []
    for lab, flag in FLAGS.items():
        sit = home(2018, "WALES", [dict(T, **{CONF: flag})], 6000, 1500)
        sim = Simulation(situation=sit)
        lines.append(f"FORM {lab} " + " ".join(f"{z}:{int(sim.calculate(CONF, z)[0])}/{sim.calculate('universal_credit', z)[0]:.2f}" for z in range(2018, 2025)))
    pytest.fail("\n".join(lines), pytrace=False)


def test_two_families():
    """A's entry and B's entry in different years or forms."""
    lines = []
    for lab, a, b in (("A18 B19", {2018: True}, {2019: True}), ("A18 B20", {2018: True}, {2020: True}), ("A19 B19-05", {2019: True}, {"2019-05": True}),
                      ("A18:3 B19", {"year:2018:3": True}, {2019: True}), ("A20-01 B20-05", {"2020-01": True}, {"2020-05": True}), ("A21 B22", {2021: True}, {2022: True})):
        sit = home(2018, "WALES", [dict(T, **{CONF: a})], 6000, 1500)
        o = home(2018, "WALES", [dict(T, **{CONF: b})], 6000, 1500)
        sit["people"]["q"] = o["people"]["p0"]
        sit["benunits"]["c"] = {**o["benunits"]["b"], "members": ["q"]}
        sit["households"]["i"] = {**o["households"]["h"], "members": ["q"]}
        sim = Simulation(situation=sit)
        lines.append(f"TWO {lab} " + " ".join(f"{z}:{''.join(str(int(v)) for v in sim.calculate(CONF, z))}" for z in range(2018, 2025)))
    pytest.fail("\n".join(lines), pytrace=False)


def test_description():
    lines = []
    trader = dict(age=25, self_employment_income=4000, hours_worked=1900, employment_status="FT_SELF_EMPLOYED", **{CONF: {2026: True}})
    folk = [trader, dict(age=25, employment_income=10000, hours_worked=1000), dict(age=8, would_claim_scp=True)]
    for lab, rent, extra in (("rent0", 0, {}), ("rent9600", 9600, {}), ("nominated", 0, {"uc_is_responsible_carer": {2026: True}})):
        fk = [dict(folk[0], **extra), *([dict(folk[1], **({"uc_is_responsible_carer": {2026: False}} if extra else {}))]), folk[2]]
        sim = Simulation(situation=home(2026, "SCOTLAND", fk, rent, 1000))
        for z in (2026, 2027):
            lines.append(f"DESC {lab} {z} " + " ".join(f"{sim.calculate(o, z, map_to='household')[0]:.2f}" for o in SHOW))
            for n in ("council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_earned_income",
                      "council_tax_reduction_working_age_earnings_disregard", "council_tax_reduction_relevant_universal_credit_payments", "council_tax_reduction_working_age_unearned_income"):
                if not extra and not rent:
                    v = sim.calculate(n, z, map_to="household")[0]
                    lines[-1] += f" {n[36 if 'working' in n else 22:]}={v:.2f}"
    s = Simulation(situation=home(2026, "SCOTLAND", [dict(age=25, best_start_pregnancy_weeks={2026: 26}, best_start_foods_pregnancy_paid_weeks={2026: 28}, lifetime_isa_withdrawals={2026: 20000})], 0, 0))
    for z in (2026, 2027):
        lines.append(f"DESC single {z} " + " ".join(f"{n}={s.calculate(n, z)[0]:.2f}" for n in ("best_start_pregnancy_and_baby_payment", "best_start_foods", "lifetime_isa_withdrawal_charge")))
    plain = [n for n, v in system.variables.items() if v.is_input_variable()]
    lines.append(f"COUNT plain {len(plain)} year-specific {len(YEAR_SPECIFIC_INPUTS)} with formula {len([n for n in YEAR_SPECIFIC_INPUTS if n not in plain])}")
    pytest.fail("\n".join(lines), pytrace=False)
