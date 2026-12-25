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
    F = {"country": "ENGLAND"}
    me = dict(PIP, rent_paid_as_lodger=1040)
    for lab, p in {"co-lodger couple": [LODGER, dict(age=29)], "co-lodger couple, partner entered not liable": [dict(LODGER, pays_rent_to_householder=True), dict(age=29, pays_rent_to_householder=False)], "co-lodger and idle friend apart": None}.items():
        fams = [([dict(age=60)], {}), ([me], {})] + ([(p, {})] if p else [([LODGER], {}), ([dict(age=29)], {})])
        show(lab, [(fams, F)], ["IS", "sdp"], every=True)
    n = ["HBam", "sdp", "tot", "dis", "HB"]
    for nm in ("housing_benefit_severe_disability_premium", "benefits_premiums"):
        show(f"alone, {nm} off", [([([E9], HB)], R)], n, reform=off(nm))
        show(f"lodger, {nm} off", [([([E9], HB), ([LODGER], {})], R)], n, reform=off(nm))
    hosp = dict(age=39, would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay=True)
    for c in ("ENGLAND", "NORTHERN_IRELAND", "UNKNOWN"):
        show(f"hospital couple+lodger {c}", [([([PIP, hosp], HB), ([LODGER], {})], {"country": c})], ["IS", "HBam", "sdp"])
        show(f"PIP landlord {c}", [([([PIP], HB), ([LODGER], {})], {"country": c})], ["IS", "HBam", "sdp"])
    pytest.fail("\n" + "\n".join(LINES))
