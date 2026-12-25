import numpy as np
import pytest
from policyengine_core.reforms import Reform

Y = 2025
OUT = [("IS", "income_support_applicable_amount"), ("ISaw", "income_support"),
    ("HBam", "housing_benefit_applicable_amount"), ("sdp", "housing_benefit_severe_disability_premium"),
    ("tot", "benefits_premiums"), ("dis", "housing_benefit_special_earnings_disregard_eligible"),
    ("HB", "housing_benefit"), ("CTR", "council_tax_reduction"), ("WHP", "winter_heating_payment"),
    ("net", "household_net_income")]


def off(name):
    class x(Reform):
        def apply(self):
            self.neutralize_variable(name)
    return x


def build(homes, year=Y, axes=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    d = lambda x: {k: (v if isinstance(v, dict) else {year: v}) for k, v in x.items()}
    for h, (fams, hh) in enumerate(homes):
        al = []
        for f, (people, inputs) in enumerate(fams):
            m = [f"p{h}_{f}_{i}" for i in range(len(people))]
            for n, p in zip(m, people):
                s["people"][n] = d(p)
            al += m
            s["benunits"][f"b{h}_{f}"] = {"members": m, **d(inputs)}
        s["households"][f"h{h}"] = {"members": al, **d(hh)}
    if axes:
        s["axes"] = axes
    return s


LINES = []


def show(label, homes, names=None, year=Y, axes=None, every=False, **kw):
    from policyengine_uk import Simulation
    try:
        sim = Simulation(situation=build(homes, year, axes), **kw)
        t = []
        for k, v in OUT:
            if names and k not in names:
                continue
            a = np.asarray(sim.calculate(v, year)).astype(float)
            t.append(k + "=" + (",".join(f"{x:.2f}" for x in a) if every else f"{a[0]:.2f}"))
        LINES.append(label + ": " + " ".join(t))
    except Exception as e:
        LINES.append(label + ": ERR " + repr(e)[:200])


PIP = dict(age=40, pip_dl_category="STANDARD")
LODGER = dict(age=30, rent_paid_as_lodger=1040)
HB = dict(housing_benefit_eligible=True, housing_benefit_on_passporting_benefit=False)
E9 = dict(PIP, employment_income=9000)
R = {"rent": 6000, "country": "ENGLAND"}


def test_special():
    n = ["HBam", "sdp", "tot", "dis", "HB"]
    alone = ([([E9], HB)], R)
    show("alone SDP only", [alone], n)
    show("alone, lodger", [([([E9], HB), ([LODGER], {})], R)], n)
    show("alone, friend 30 pays nothing", [([([E9], HB), ([dict(age=30)], {})], R)], n)
    for t in ("working_age_benefits_premiums", "benefits_premiums"):
        show(f"alone, {t} off", [alone], n, reform=off(t))
        show(f"alone, {t} entered 0", [([([E9], dict(HB, **{t: 0}))], R)], n)
        show(f"alone, {t} entered 3000", [([([E9], dict(HB, **{t: 3000}))], R)], n)
        show(f"alone, neighbour enters {t}", [alone, ([([dict(age=45)], {t: 1000})], R)], n)
        show(f"lodger, neighbour enters {t}", [([([E9], HB), ([LODGER], {})], R), ([([dict(age=45)], {t: 1000})], R)], n + ["IS"])
    show("alone, pension total off", [alone], n, reform=off("pension_age_benefits_premiums"))
    pen = dict(age=72, aa_category="LOWER", employment_income=9000)
    show("pensioner lodger", [([([pen], HB), ([LODGER], {})], R)], n)
    show("pensioner lodger tot off", [([([pen], HB), ([LODGER], {})], R)], n, reform=off("benefits_premiums"))
    show("WA sdp off", [([([E9], HB), ([LODGER], {})], R)], n, reform=off("severe_disability_premium"))
    show("HB sdp off", [([([E9], HB), ([LODGER], {})], R)], n, reform=off("housing_benefit_severe_disability_premium"))
    # whole-model Income Support award
    par = dict(PIP, is_disabled_for_benefits=True, income_support_reported=5000)
    fam = [([par, dict(age=3)], {}), ([LODGER], {})]
    for c in ("ENGLAND", "SCOTLAND", "NORTHERN_IRELAND"):
        show(f"lone parent IS {c}", [(fam, {"country": c, "council_tax": 1500})], ["IS", "ISaw", "CTR", "WHP", "net"])
    # son, mother, co-lodger
    son = dict(PIP, rent_paid_as_lodger=1040, householder_relationship="CLOSE_RELATIVE")
    mum = dict(age=75, aa_category="LOWER")
    for label, fams in {
        "son+mother+lodger": [([son], {}), ([mum], {}), ([LODGER], {})],
        "son+mother+lodger+lodger's idle son 19": [([son], {}), ([mum], {}), ([dict(LODGER, age=45), dict(age=19)], {})],
        "son+mother+mother's husband(no AA)+lodger": [([son], {}), ([mum, dict(age=74)], {}), ([LODGER], {})],
        "son pays 0+mother+lodger": [([dict(son, rent_paid_as_lodger=0)], {}), ([mum], {}), ([LODGER], {})],
        "son (sharer)+mother+lodger": [([son], {"liable_for_share_of_household_rent": True}), ([mum], {}), ([LODGER], {})],
        "mother claims, son+lodger": [([dict(mum, age=60, aa_category="NONE", pip_dl_category="STANDARD", is_household_head=True)], {}), ([dict(son, pip_dl_category="NONE")], {}), ([LODGER], {})],
        "son entered payer": [([dict(PIP, pays_rent_to_householder=True, householder_relationship="CLOSE_RELATIVE")], {}), ([mum], {}), ([dict(age=30, pays_rent_to_householder=True)], {})],
        "son entered payer, lodger pays": [([dict(PIP, pays_rent_to_householder=True, householder_relationship="CLOSE_RELATIVE")], {}), ([mum], {}), ([LODGER], {})],
    }.items():
        show(label, [(fams, {"country": "ENGLAND"})], ["IS", "sdp"], every=True)
    # axes
    ax = lambda name, idx=0: [[{"name": name, "count": 3, "min": 0, "max": 2080, "period": Y, "index": idx}]]
    two = [([([PIP], {}), ([LODGER], {})], {}), ([([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder=True)], {})], {})]
    show("axes earnings, other home entered", two, ["IS", "sdp"], axes=ax("employment_income"), every=True)
    show("axes rent_paid_as_lodger", [([([PIP], {}), ([dict(age=30)], {})], {})], ["IS", "sdp"], axes=ax("rent_paid_as_lodger", 1), every=True)
    show("axes entered premium", [([([PIP], {}), ([LODGER], {})], {}), ([([PIP], {})], {})], ["IS", "sdp"], axes=ax("severe_disability_premium", 1), every=True)
    show("entry given for 2026 only, run 2025", [([([PIP], {}), ([LODGER], {})], {}), ([([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder={2026: True})], {})], {})], ["IS", "sdp"], every=True)
    show("entry given for 2024 only, run 2025", [([([PIP], {}), ([LODGER], {})], {}), ([([dict(age=50)], {}), ([dict(age=30, pays_rent_to_householder={2024: True})], {})], {})], ["IS", "sdp"], every=True)
    # reg 9 input
    for who in (0, 1):
        ppl = [dict(LODGER, pip_dl_category="STANDARD"), dict(age=29)]
        ppl[who]["housing_benefit_regulation_9_exclusion"] = True
        show(f"reg9 on {who}", [([([PIP], {}), (ppl, {})], {})], ["IS", "sdp"], every=True)
        show(f"reg9 on {who}, pension", [([([dict(age=72, aa_category="LOWER")], {}), (ppl, {})], {})], ["IS", "sdp"], every=True)
    show("shared test entered true, lodger", [([([PIP], {"has_non_dependant_for_severe_disability_premium": True}), ([LODGER], {})], {})], ["IS", "sdp"])
    show("shared test entered true, nobody", [([([PIP], {"has_non_dependant_for_severe_disability_premium": True})], {})], ["IS", "sdp"])
    pytest.fail("\n" + "\n".join(LINES))
