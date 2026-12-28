"""Throwaway: every value that 400 made-up homes a year hold, as hashes, to compare two versions bit for bit."""
import base64, hashlib, json, sys, time, zlib
import multiprocessing, resource
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pytest
from policyengine_uk import Simulation

N = 400
YEARS = [2015, 2019, 2021, 2025, 2027]
REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
WANTED = ["gov_balance", "household_net_income", "hbai_household_net_income", "income_tax", "gift_aid_charge", "tax_credits", "marginal_tax_rate"][:6]


def draw(year):
    rng = np.random.default_rng(3592_00 + year)
    r2 = lambda a, b: round(float(rng.uniform(a, b)), 2)
    maybe = lambda p, v: v if rng.random() < p else 0.0
    pick = lambda xs: xs[int(rng.integers(len(xs)))]
    pa = {2015: 10600, 2019: 12500}.get(year, 12570)

    def grown(age, donor, landlord, saver, trader):
        f = dict(age=age)
        old = age >= 67
        f["employment_income"] = maybe(.15 if old else .75, pick([float(pa), pa + 1000.0, r2(2000, pa), r2(pa, pa + 9000), r2(pa, 30000), r2(30000, 130000)]))
        f["self_employment_income"] = maybe(.9 if trader else 0, pick([-2000.0, float(pa), r2(1000, pa), r2(pa, 25000)]))
        f["state_pension_reported"] = r2(3000, 11500) if old else 0.0
        f["private_pension_income"] = maybe(.5 if old else .05, r2(200, 14000))
        f["savings_interest_income"] = maybe(.3, r2(10, 7000))
        f["dividend_income"] = maybe(.2, r2(50, 9000))
        f["capital_gains_before_response"] = maybe(.15, r2(500, 40000))
        f["gift_aid"] = maybe(.75 if donor else 0, pick([r2(5, 300), r2(300, 3000), r2(3000, 12000)]))
        f["personal_pension_contributions"] = maybe(.8 if saver else 0, pick([r2(50, 900), r2(900, 6000)]))
        f["employee_pension_contributions"] = maybe(.15, r2(100, 1500))
        rent = pick([r2(100, 1000), r2(1000, 4000), r2(4000, 15000)]) if landlord else 0.0
        f["property_income"] = f["property_rental_income"] = rent
        f["property_finance_costs"] = maybe(.8, r2(100, 6000)) if landlord else 0.0
        carer = rng.random() < .06
        f["care_hours"] = 40.0 if carer else 0.0
        f["carers_allowance_reported"] = 4000.0 if carer else 0.0
        f["esa_income_reported"] = maybe(.04, 5000.0)
        f["pip_dl_category"] = pick(["ENHANCED", "STANDARD"]) if rng.random() < .08 else "NONE"
        return f

    homes = []
    for h in range(N):
        units = []
        for u in range(1 if h % 4 else 2):
            age = pick([24, 34, 45, 58, 66, 71, 79])
            donor, landlord = rng.random() < .85, rng.random() < .5
            facts = dict(donor=donor, landlord=landlord, saver=rng.random() < .5, trader=rng.random() < .3)
            unit = [grown(age, **facts)]
            pair = rng.random() < .7
            if pair:
                unit.append(grown(max(20, age - pick([0, 1, 4, 12])), rng.random() < .5, rng.random() < .35, rng.random() < .4, rng.random() < .2))
            if age < 60:
                unit += [dict(age=pick([0, 3, 7, 12, 17])) for _ in range(pick([0, 0, 1, 2]))]
            units.append((unit, pair and rng.random() < .85, rng.random() < .7))
        homes.append(dict(units=units, region=pick(REG), rent=maybe(.7, r2(3000, 13000)), council_tax=r2(900, 2500)))
    return homes


def build(year, homes, reform):
    P, B, H, i = {}, {}, {}, 0
    keys = {k for home in homes for unit, _, _ in home["units"] for d in unit for k in d}
    blank = {k: 0.0 for k in keys} | {"pip_dl_category": "NONE"}
    for h, home in enumerate(homes):
        members = []
        for u, (unit, married, claims) in enumerate(home["units"]):
            ids = []
            for d in unit:
                P[f"p{i}"] = {k: {year: v} for k, v in (blank | d).items()}
                ids.append(f"p{i}")
                i += 1
            B[f"b{h}_{u}"] = dict(members=ids, is_married={year: married}, would_claim_uc={year: claims},
                                  would_claim_housing_benefit={year: claims}, would_claim_pc={year: claims})
            members += ids
        H[f"h{h}"] = dict(members=members, region={year: home["region"]}, rent={year: home["rent"]}, council_tax={year: home["council_tax"]},
                          tenure_type={year: "RENT_FROM_COUNCIL" if home["rent"] else "OWNED_OUTRIGHT"})
    span = f"{year}-01-01.{year + 1}-12-31"
    reforms = {"none": None, "rate": {"gov.hmrc.income_tax.rates.uk[0].rate": {span: 0.25}}, "pension": {"gov.contrib.cec.state_pension_increase": -0.1}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=reforms[reform])


START = time.time()
JOBS = [(1079, 2027, 'rate'), (1079, 2027, 'pension'), (1078, 2027, 'rate'), (1078, 2027, 'pension'), (1077, 2027, 'rate'), (1077, 2027, 'pension'), (1076, 2027, 'rate'), (1076, 2027, 'pension'), (1075, 2027, 'rate'), (1075, 2027, 'pension'), (1074, 2027, 'rate'), (1074, 2027, 'pension'), (1073, 2027, 'rate'), (1073, 2027, 'pension'), (1072, 2027, 'rate'), (1072, 2027, 'pension'), (1071, 2027, 'rate'), (1071, 2027, 'pension'), (1070, 2027, 'rate'), (1070, 2027, 'pension'), (1069, 2027, 'rate'), (1069, 2027, 'pension'), (1068, 2027, 'rate'), (1068, 2027, 'pension'), (1067, 2027, 'rate'), (1067, 2027, 'pension'), (1066, 2027, 'rate'), (1066, 2027, 'pension'), (1065, 2027, 'rate'), (1065, 2027, 'pension'), (1064, 2027, 'rate'), (1064, 2027, 'pension'), (1063, 2027, 'rate'), (1063, 2027, 'pension'), (1062, 2027, 'rate'), (1062, 2027, 'pension'), (1061, 2027, 'rate'), (1061, 2027, 'pension'), (1060, 2027, 'rate'), (1060, 2027, 'pension'), (1059, 2027, 'rate'), (1059, 2027, 'pension'), (1058, 2027, 'rate'), (1058, 2027, 'pension'), (1057, 2027, 'rate'), (1057, 2027, 'pension'), (1056, 2027, 'rate'), (1056, 2027, 'pension'), (1055, 2027, 'rate'), (1055, 2027, 'pension'), (1054, 2027, 'rate'), (1054, 2027, 'pension'), (1053, 2027, 'rate'), (1053, 2027, 'pension'), (1052, 2027, 'rate'), (1052, 2027, 'pension'), (1051, 2027, 'rate'), (1051, 2027, 'pension'), (1050, 2027, 'rate'), (1050, 2027, 'pension'), (1049, 2027, 'rate'), (1049, 2027, 'pension'), (1048, 2027, 'rate'), (1048, 2027, 'pension'), (1047, 2027, 'rate'), (1047, 2027, 'pension'), (1046, 2027, 'rate'), (1046, 2027, 'pension'), (1045, 2027, 'rate'), (1045, 2027, 'pension'), (1044, 2027, 'rate'), (1044, 2027, 'pension'), (1043, 2027, 'rate'), (1043, 2027, 'pension'), (1042, 2027, 'rate'), (1042, 2027, 'pension'), (1041, 2027, 'rate'), (1041, 2027, 'pension'), (1040, 2027, 'rate'), (1040, 2027, 'pension'), (1039, 2027, 'rate'), (1039, 2027, 'pension'), (1038, 2027, 'rate'), (1038, 2027, 'pension'), (1037, 2027, 'rate'), (1037, 2027, 'pension'), (1036, 2027, 'rate'), (1036, 2027, 'pension'), (1035, 2027, 'rate'), (1035, 2027, 'pension'), (1034, 2027, 'rate'), (1034, 2027, 'pension'), (1033, 2027, 'rate'), (1033, 2027, 'pension'), (1032, 2027, 'rate'), (1032, 2027, 'pension'), (1031, 2027, 'rate'), (1031, 2027, 'pension'), (1030, 2027, 'rate'), (1030, 2027, 'pension'), (1029, 2027, 'rate'), (1029, 2027, 'pension'), (1028, 2027, 'rate'), (1028, 2027, 'pension'), (1027, 2027, 'rate'), (1027, 2027, 'pension'), (1026, 2027, 'rate'), (1026, 2027, 'pension'), (1025, 2027, 'rate'), (1025, 2027, 'pension'), (1024, 2027, 'rate'), (1024, 2027, 'pension'), (1023, 2027, 'rate'), (1023, 2027, 'pension'), (1022, 2027, 'rate'), (1022, 2027, 'pension'), (1021, 2027, 'rate'), (1021, 2027, 'pension'), (1020, 2027, 'rate'), (1020, 2027, 'pension'), (1019, 2027, 'rate'), (1019, 2027, 'pension'), (1018, 2027, 'rate'), (1018, 2027, 'pension'), (1017, 2027, 'rate'), (1017, 2027, 'pension'), (1016, 2027, 'rate'), (1016, 2027, 'pension'), (1015, 2027, 'rate'), (1015, 2027, 'pension'), (1014, 2027, 'rate'), (1014, 2027, 'pension'), (1013, 2027, 'rate'), (1013, 2027, 'pension'), (1012, 2027, 'rate'), (1012, 2027, 'pension'), (1011, 2027, 'rate'), (1011, 2027, 'pension'), (1010, 2027, 'rate'), (1010, 2027, 'pension'), (1009, 2027, 'rate'), (1009, 2027, 'pension'), (1008, 2027, 'rate'), (1008, 2027, 'pension'), (1007, 2027, 'rate'), (1007, 2027, 'pension'), (1006, 2027, 'rate'), (1006, 2027, 'pension'), (1005, 2027, 'rate'), (1005, 2027, 'pension'), (1004, 2027, 'rate'), (1004, 2027, 'pension'), (1003, 2027, 'rate'), (1003, 2027, 'pension'), (1002, 2027, 'rate'), (1002, 2027, 'pension'), (1001, 2027, 'rate'), (1001, 2027, 'pension'), (1000, 2027, 'rate'), (1000, 2027, 'pension')]
# These parts are too slow for one run: do their homes one by one.
SLOW = {2025: (1027, 1028), 2027: ()}
MARKS = [job for job in JOBS if job[0] in SLOW[job[1]]]
JOBS = [(2000 + (p - 1000) * 5 + i, y, r) for p, y, r in MARKS for i in range(5)] + [job for job in JOBS if job not in MARKS]

EXTRA = False
if EXTRA and JOBS and JOBS[-1][1] == 2027:
    import inspect
    from policyengine_uk.variables.gov.hmrc.income_tax.allowances import uses_property_allowance as module
    if "weighed" in inspect.signature(module.compared_gift_aid_charge).parameters:
        JOBS = [(2000 + home, 2025, r) for home in range(135, 145) for r in ("pension", "rate")] + JOBS


def child(send, job):
    try: send.send(case(*job))
    except BaseException as e: send.send(f"BROKE|{job}|{type(e).__name__} {str(e)[:150]}")


@pytest.mark.parametrize("worker", range(4))
def test_same(worker):
    marks = [f"SAME|{y}.{p}|{r}|0s|0 values|SPLIT, 0 MB|DIGEST 0" for p, y, r in MARKS] if worker == 0 else []
    lines, context = marks, multiprocessing.get_context("fork")
    for job in JOBS[worker::4]:
        if time.time() - START > 840: break
        get, send = context.Pipe(False)
        process = context.Process(target=child, args=(send, job)); process.start(); send.close()
        try:
            lines.append(get.recv() if get.poll(max(5, 1040 - (time.time() - START))) else f"LATE|{job}")
        except EOFError:
            lines.append(f"DIED|{job}")
        process.terminate(); process.join()
    pytest.fail("\n".join(lines), pytrace=False)


def case(part, year, reform):
    sys.setrecursionlimit(5000)
    t = time.time()
    homes = [draw(year)[part - 2000]] if part >= 2000 else draw(year)[(part - 1000) * 5 : (part - 1000) * 5 + 5] if part >= 1000 else draw(year)[part * 25 : part * 25 + 25]
    sim = build(year, homes, reform)
    for name in WANTED if reform == "none" else ["household_net_income", "income_tax", "gift_aid_charge"]:
        sim.calculate(name, year)
    held = {}
    for population in sim.populations.values():
        for name, holder in sorted(population._holders.items()):
            for key, a in sorted(holder._memory_storage._arrays.items()):
                a = np.asarray(a)
                held[f"{name}|{key}"] = hashlib.sha256(repr((a.dtype.str, a.shape)).encode() + a.tobytes()).hexdigest()[:10]
    charge = np.asarray(sim.calculate("gift_aid_charge", year))
    home = sim.populations["household"]
    note = f"{int(home.any(charge > 0).sum())} homes charged of {home.count}, elections {int(np.asarray(sim.calculate('makes_marriage_allowance_election', year)).sum())}, allowance {int(np.asarray(sim.calculate('uses_property_allowance', year)).sum())}"
    return (f"SAME|{year}.{part}|{reform}|{time.time() - t:.0f}s|{len(held)} values|{note}, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB|DIGEST {hashlib.sha256(json.dumps(sorted(held.items())).encode()).hexdigest()[:24]}")
