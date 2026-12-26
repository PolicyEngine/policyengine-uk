import copy, json, sys
import numpy as np
from policyengine_uk import Simulation
Q = "tax_free_childcare_eligible_declaration_periods"
Y = 2026
V = ["tax_free_childcare", "tax_free_childcare_without_universal_credit", "universal_credit", "forgoes_universal_credit_for_tax_free_childcare", "uc_childcare_element", "childcare_grant", "council_tax_benefit", "scottish_child_payment", "household_net_income"]
out = {}


def sit(families, region="LONDON", rent=0, year=Y, together=True):
    pe, bu, hh = {}, {}, {}
    for f, fam in enumerate(families):
        fam = copy.deepcopy(fam); names = []
        for i, p in enumerate(fam.pop("people")):
            n = f"p{f}_{i}"; names.append(n); pe[n] = {k: (v if isinstance(v, dict) else {year: v}) for k, v in p.items()}
        bu[f"b{f}"] = dict(members=names, **{k: (v if isinstance(v, dict) else {year: v}) for k, v in fam.items()})
        hh[f"h{f}"] = dict(members=names, region={year: region}, **({"rent": {year: rent}, "tenure_type": {year: "RENT_PRIVATELY"}} if rent else {}))
    return dict(people=pe, benunits=bu, households=hh)


def show(name, fn):
    try:
        r = fn()
        out[name] = r if isinstance(r, str) else "; ".join(f"{k} {'/'.join(f'{x:.2f}' for x in v)}" for k, v in r.items())
    except Exception as e:
        out[name] = "ERR " + type(e).__name__ + str(e)[:150]


SHORT = dict(zip(V, ["tfc", "weighed", "uc", "forgoes", "ucchild", "grant", "ctr", "scp", "net"]))
P_ = {"tax_free_childcare", "tax_free_childcare_without_universal_credit", "childcare_grant", "scottish_child_payment"}
def calc(s, year=Y):
    r = {}
    for v in V:
        x = np.asarray(s.calculate(v, year)).astype(float)
        if v in P_: x = np.asarray(s.populations["benunit"].sum(x)) if False else x
        if v in P_: x = x[x != 0] if x.any() else x[:1]
        r[SHORT[v]] = x
    return r


def adult(pay, **k): return dict(age=39, employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True, **k)
def kid(born, spend, **k):
    age = Y - born // 10000 - (born % 10000 > 406)
    return dict(age=age, date_of_birth=born, childcare_expenses=spend, is_parent=False, is_claimant_or_partner=False, **k)
DLA = dict(dla_sc_category="MIDDLE")
go = lambda name, *fam, **k: show(name, lambda: calc(Simulation(situation=sit(list(fam), **k))))
STU = dict(current_education="TERTIARY", childcare_grant_full_time_student=True)

go("T1 54k 3650 b2015 DLA", dict(people=[adult(54000), kid(20150505, 3650, **DLA)]))
go("T1 same, no UC claim", dict(people=[adult(54000), kid(20150505, 3650, **DLA)], would_claim_uc=False))
go("T2 54k 2000 1q", dict(people=[adult(54000), kid(20150505, 2000)], **{Q: 1}))
go("T2 same, no UC claim", dict(people=[adult(54000), kid(20150505, 2000)], would_claim_uc=False, **{Q: 1}))
for q in (None, 0, 1, 2, 3, 4, 9, -1): go(f"C1 48k 10000 b2013 DLA q={q}", dict(people=[adult(48000), kid(20130505, 10000, **DLA)], **({} if q is None else {Q: q})))
for q in (None, 0, 1, 2, 3, 4): go(f"C2 54k 10000 b2013 flag q={q}", dict(people=[adult(54000), kid(20130505, 10000, is_disabled_for_benefits=True)], **({} if q is None else {Q: q})))
for q in (1, 2, 3): go(f"C2 54k 10000 b2013 flag, only {q} entered for 2025", dict(people=[adult(54000), kid(20130505, 10000, is_disabled_for_benefits=True)], **{Q: {2025: q}}))
go("C2 2025:4 and 2026:1", dict(people=[adult(54000), kid(20130505, 10000, is_disabled_for_benefits=True)], **{Q: {2025: 4, 2026: 1}}))
fam = lambda **k: dict(people=[adult(54000), kid(20130505, 10000, is_disabled_for_benefits=True)], **k)
go("D two families, first enters 1, second nothing", fam(**{Q: 1}), fam())
go("D two families, first enters 1, second 4", fam(**{Q: 1}), fam(**{Q: 4}))
go("D two families, neither", fam(), fam())
go("E three children one disabled 60k q=2", dict(people=[adult(60000), kid(20130505, 26000, **DLA), kid(20160101, 12000), kid(20200101, 12000)], **{Q: 2}))
go("E three children one disabled 60k", dict(people=[adult(60000), kid(20130505, 26000, **DLA), kid(20160101, 12000), kid(20200101, 12000)]))
for pay in (9000, 11000, 14000, 17000, 20000):
    for q in (None, 0, 1, 4):
        for uc in (True, False):
            go(f"S student {pay} b2013 DLA uc={uc} q={q}", dict(people=[adult(pay, **STU), kid(20130505, 3650, **DLA)], would_claim_uc=uc, **({} if q is None else {Q: q})))
# a couple with one student: small Universal Credit, so there is a choice
for pay in (34000, 38000, 42000):
    for q in (None, 0, 1):
        go(f"S couple {pay}+student 9000 b2018 q={q}", dict(people=[adult(pay), adult(9000, **STU), kid(20180505, 6000)], is_married=True, **({} if q is None else {Q: q})))
for q in (None, 0, 1, 2): go(f"X Scotland 54k flag q={q}", dict(people=[adult(54000), kid(20130505, 10000, is_disabled_for_benefits=True)], **({} if q is None else {Q: q})), region="SCOTLAND")
C = "gov.hmrc.tax_free_childcare."
R = lambda **k: {C + a.replace("__", "."): {"2015-01-01.2035-12-31": b} for a, b in k.items()}
for nm, r in dict(rate40=R(contribution__rate=.4, contribution__disabled_child=9000), periods12=R(declaration_periods_per_year=12), ucallowed=R(disqualifying_benefits=["child_tax_credit", "working_tax_credit"])).items():
    for q in (None, 1, 4): show(f"R {nm} q={q}", lambda: calc(Simulation(situation=sit([fam(**({} if q is None else {Q: q}))]), reform=r)))
def later():
    s = Simulation(situation=sit([fam()])); s.set_input(Q, Y, np.array([1])); return calc(s)
show("I set_input after building", later)
def mtr():
    s = Simulation(situation=sit([fam(**{Q: 1})])); return "mtr " + "/".join(f"{x:.4f}" for x in s.calculate("marginal_tax_rate", Y)) + f" cliff {s.calculate('universal_credit', Y)[0]:.2f}"
show("I marginal tax rate q=1", mtr)
def clone():
    s = Simulation(situation=sit([fam(**{Q: 1})])); s.calculate("household_net_income", Y); return calc(s.clone())
show("I clone after calculating", clone)
def base():
    s = Simulation(situation=sit([fam(**{Q: 1})]), reform=R(contribution__rate=.4)); return calc(s.baseline)
show("I baseline of a reform", base)
def axes(name, lo, hi, **k):
    def f():
        x = sit([fam(**k)]); x["axes"] = [[{"name": name, "count": 5, "min": lo, "max": hi, "period": Y}]]
        s = Simulation(situation=x)
        return " ".join(f"{v}:" + "/".join(f"{z:.0f}" for z in np.asarray(s.calculate(v, Y))) for v in (Q, "universal_credit", "household_net_income"))
    return f
show("A axis on quarters 0-4", axes(Q, 0, 4)); show("A axis on quarters, one entered", axes(Q, 0, 4, **{Q: 1})); show("A axis on pay, 1 entered", axes("employment_income", 40000, 70000, **{Q: 1}))
json.dump(out, open(sys.argv[1], "w"))
