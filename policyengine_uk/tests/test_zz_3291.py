"""Throwaway: the open points of #3291, on main and on the bundle."""

import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_3291_lib import ROOT, main_tree, run, show

W = "lifetime_isa_withdrawals"
HOME = W + "_towards_first_home"
WEEKS = "best_start_pregnancy_weeks"
FOOD = "best_start_foods_pregnancy_paid_weeks"
BABIES = "best_start_expected_babies"
UC = "uc_is_in_pregnancy_or_post_confinement_period"
CHARGE = "lifetime_isa_withdrawal_charge"
GRANT = "best_start_pregnancy_and_baby_payment"
DEFAULT = {W: 0, HOME: 0, WEEKS: 0, FOOD: 0, BABIES: 1, UC: False}
READ = [(n, None) for n in (W, HOME, WEEKS, FOOD, UC, BABIES, CHARGE, GRANT)] + [
    (n, "household") for n in ("best_start_foods", "universal_credit", "council_tax_benefit", "household_net_income")
]
NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def draw(rng, homes, years):
    out = []
    for h in range(homes):
        trader = rng.random() < 0.6
        first = {"age": rng.choice([24, 31, 38]), "hours_worked": 1900}
        if trader:
            first.update(self_employment_income=rng.choice([4000, 7000, 11000, -1000]), employment_status="FT_SELF_EMPLOYED")
        else:
            first.update(employment_income=rng.choice([0, 9000, 24000]))
        people = [first]
        if rng.random() < 0.4:
            people.append({"age": 33, "employment_income": 8000, "hours_worked": 900})
        facts = {}  # (person or None for the family, name) -> {year: value}
        for i in range(len(people)):
            for y in years:
                if rng.random() < 0.3:
                    facts.setdefault((i, W), {})[y] = rng.choice([4000, 8000, 20000, 12345])
        for y in years:
            if rng.random() < 0.3:
                facts.setdefault((0, WEEKS), {})[y] = rng.choice([23, 24, 30])
                facts.setdefault((None, BABIES), {})[y] = rng.choice([1, 2, 3])
            if rng.random() < 0.3:
                facts.setdefault((0, FOOD), {})[y] = rng.choice([10, 28])
            if rng.random() < 0.35:
                facts.setdefault((0, UC), {})[y] = True
        out.append(dict(people=people, facts=facts, region=NATIONS[h % 4], rent=rng.choice([0, 6000]), tax=rng.choice([0, 1500])))
    return out


def situation(homes, start, key):
    """key(fact years) -> the periods to enter them under."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, home in enumerate(homes):
        names = [f"p{h}_{i}" for i in range(len(home["people"]))]
        for i, (n, person) in enumerate(zip(names, home["people"])):
            s["people"][n] = {k: {start: v} for k, v in person.items()}
            for (who, name), by_year in home["facts"].items():
                if who == i:
                    s["people"][n][name] = key(name, by_year)
        s["benunits"][f"b{h}"] = {"members": names, "would_claim_uc": {start: True}}
        for (who, name), by_year in home["facts"].items():
            if who is None:
                s["benunits"][f"b{h}"][name] = key(name, by_year)
        s["households"][f"h{h}"] = {
            "members": names, "region": {start: home["region"]}, "rent": {start: home["rent"]}, "council_tax": {start: home["tax"]},
        }
    return s


def explicit(homes, years):
    """The same homes with every year stated, by year: no copying anywhere."""
    full = [dict(h, facts={
        **{(i, n): {y: h["facts"].get((i, n), {}).get(y, DEFAULT[n]) for y in years} for i in range(len(h["people"])) for n in DEFAULT if n != BABIES},
        (None, BABIES): {y: h["facts"].get((None, BABIES), {}).get(y, 1) for y in years},
    }) for h in homes]
    return situation(full, years[0], lambda name, by_year: {str(y): v for y, v in by_year.items()})


def encoder(rng, form):
    def key(name, by_year):
        out = {}
        ys = sorted(by_year)
        while ys:
            y = ys.pop(0)
            kind = form if form != "mixed" else rng.choice(["year", "month"])
            if form == "span" and ys and ys[0] == y + 1 and by_year[ys[0]] == by_year[y]:
                ys.pop(0)
                out[f"year:{y}:2"] = by_year[y]
            elif kind == "month":
                out[f"{y}-{rng.randint(1, 12):02d}"] = by_year[y]
            else:
                out[str(y)] = by_year[y]
        return out
    return key


def grid(seed, years, forms, modes, homes=8):
    rng = random.Random(seed)
    jobs, truth, labels = [], [], []
    for form in forms:
        for mode in modes:
            drawn = draw(rng, homes, years[:-1])
            if form == "span":  # some facts hold for two years running
                for h in drawn:
                    for by_year in h["facts"].values():
                        for y in sorted(by_year)[:1]:
                            if y + 1 in years[:-1]:
                                by_year[y + 1] = by_year[y]
            case = dict(situation=situation(drawn, years[0], encoder(rng, form)), years=years, read=READ, mode=mode)
            jobs.append(case)
            truth.append(dict(situation=explicit(drawn, years), years=years, read=READ))
            labels.append(f"{form}/{mode}")
    main = main_tree()
    law, new, old = run(main, truth), run(ROOT, jobs), run(main, jobs)
    lines, total = [], {}
    for label, l, n, o in zip(labels, law, new, old):
        if "ERR" in l or "ERR" in n or "ERR" in o:
            lines.append(f"{label}: law {l.get('ERR')} now {n.get('ERR')} main {o.get('ERR')}")
            continue
        for k in l:
            name = k.split()[0]
            t = total.setdefault(name, dict(read=0, now_right=0, main_right=0, nearer=0, further=0))
            if any(isinstance(x[k], str) for x in (l, n, o)):
                lines.append(f"{label} {k}: {l[k] if isinstance(l[k], str) else ''} {n[k] if isinstance(n[k], str) else ''}")
                continue
            for i, (a, b, c) in enumerate(zip(l[k], n[k], o[k])):
                t["read"] += 1
                t["now_right"] += abs(a - b) < 0.015
                t["main_right"] += abs(a - c) < 0.015
                t["nearer"] += abs(a - b) < abs(a - c) - 0.015
                if abs(a - b) > abs(a - c) + 0.015:
                    t["further"] += 1
                    lines.append(f"FURTHER {label} {k} row {i}: main {c} now {b} law {a}")
    return [f"{k}: {v}" for k, v in total.items()] + lines[:25]


def test_entries_by_month_beside_entries_by_year():
    show(["%%%B10"] + grid(3291, [2024, 2025, 2026, 2027, 2028], ["year", "month", "mixed", "mixed"], ["forward"], 12))


def test_entries_for_two_years_beside_others():
    show(["%%%B9/B10 span"] + grid(3292, [2024, 2025, 2026, 2027, 2028], ["span", "span"], ["forward", "backward"], 12))


def test_clone_branch_order():
    show(["%%%B17"] + grid(3293, [2024, 2025, 2026, 2027], ["mixed"], ["backward", "clone", "branch"], 10))


def test_2020_and_2021():
    """The pregnancy exemption keeps main's answer; the other inputs stop."""
    years = [2018, 2019, 2020, 2021, 2022]
    rng = random.Random(3297)
    lines = ["%%%B7"]
    jobs, plain = [], []
    for form in ("year", "month", "mixed"):
        drawn = draw(rng, 12, years[:-1])
        jobs.append(dict(situation=situation(drawn, 2018, encoder(rng, form)), years=years, read=READ))
        only = [dict(h, facts={k: v for k, v in h["facts"].items() if k[1] == UC}) for h in drawn]
        plain.append(dict(situation=situation(only, 2018, encoder(rng, form)), years=years, read=READ))
    hand = dict(people=[dict(age=40, self_employment_income=7000, hours_worked=1900, employment_status="FT_SELF_EMPLOYED")], tax=0, rent=6000)
    four = [dict(hand, region=r, facts={(0, UC): {2019: True}}) for r in NATIONS]
    plain.append(dict(situation=situation(four, 2018, encoder(rng, "year")), years=years, read=READ))
    four = [dict(hand, region=r, facts={(0, UC): {2019: True, 2020: False}}) for r in NATIONS]
    plain.append(dict(situation=situation(four, 2018, encoder(rng, "year")), years=years, read=READ))
    main = main_tree()
    new, old = run(ROOT, jobs + plain), run(main, jobs + plain)
    moved = {}
    for j, (n, o) in enumerate(zip(new, old)):
        if "ERR" in n or "ERR" in o:
            lines.append(f"{j} now {n.get('ERR')} main {o.get('ERR')}")
            continue
        for k in n:
            name, y = k.split()
            m = moved.setdefault(("all six" if j < 3 else "UC pregnancy only", name, y), [0, 0])
            for a, b in zip(o[k], n[k]):
                m[1] += 1
                m[0] += abs(a - b) > 0.015
    for (group, name, y), (m, t) in moved.items():
        if y in ("2020", "2021") and (m or name in (UC, "universal_credit", "council_tax_benefit")):
            lines.append(f"{group} {name} {y}: moved {m} of {t}")
    for label, j in (("entered 2019", -2), ("entered 2019, no in 2020", -1)):
        for y in years:
            lines.append(f"{label} UC {y} main {old[j][f'universal_credit {y}']} now {new[j][f'universal_credit {y}']}")
    show(lines)


def test_reforms():
    people = {
        "a": {"age": {"2025": 31}, W: {"2026": 20000}, "savings_interest_income": {"2025": 4000}, "dividend_income": {"2025": 1000}, "employment_income": {"2025": 24000}},
        "b": {"age": {"2025": 31}, W: {"2027-05": 8000}, "savings_interest_income": {"2025": 400}, "employment_income": {"2025": 24000}},
    }
    s = {"people": people, "benunits": {k: {"members": [k]} for k in people}, "households": {k: {"members": [k], "region": {"2025": "WALES"}} for k in people}}
    names = [None, "adds", "subtracts", "formula", "formula_2028", "monthly", "neutralised", "charge 20%", "charge 20% from 2027", "taper 40%"]
    years = [2025, 2026, 2027, 2028, 2029]
    jobs = [dict(situation=s, reform=r, years=years, read=[(CHARGE, None), (W, None)] if r != "monthly" else [(CHARGE, None)]) for r in names]
    new, old = run(ROOT, jobs), run(main_tree(), jobs)
    lines = ["%%%B15 charge for a (20,000 in 2026) and b (8,000 in 2027), 2025 to 2029"]
    for r, n, o in zip(names, new, old):
        if "ERR" in n or "ERR" in o:
            lines.append(f"{r}: main {o.get('ERR')} now {n.get('ERR')}")
            continue
        lines.append(f"{r}: main {[o[f'{CHARGE} {y}'] for y in years]}")
        lines.append(f"{r}: now  {[n[f'{CHARGE} {y}'] for y in years]}")
    show(lines)


def records(rng, form):
    """Four people in three families; each year lists them in an order of its own."""
    pid, fam = [1, 2, 3, 4], {1: 10, 2: 10, 3: 20, 4: 30}
    fid = [10, 20, 30]
    data = {
        "person_id": {"2026": pid}, "person_benunit_id": {"2026": [fam[p] for p in pid]}, "person_household_id": {"2026": [fam[p] for p in pid]},
        "benunit_id": {"2026": fid}, "household_id": {"2026": fid}, "household_weight": {"2026": [1.0] * 3},
        "region": {"2026": ["SCOTLAND"] * 3}, "council_tax": {"2026": [0] * 3}, "rent": {"2026": [0] * 3}, "tenure_type": {"2026": ["OWNED_OUTRIGHT"] * 3},
        "age": {"2026": [31, 33, 25, 40]},
    }
    truth = {n: {} for n in DEFAULT}
    base = {n: (fid if n == BABIES else pid) for n in DEFAULT}
    for y in (2026, 2027, 2028):
        month = f"{y}-{rng.randint(1, 12):02d}"
        ids = str(y) if form in ("year", "month entries") else month
        obs = str(y) if form in ("year", "month ids") else month
        if y == 2026:
            ids = "2026"
        p2, f2 = (pid, fid) if y == 2026 else (rng.sample(pid, 4), rng.sample(fid, 3))
        data["person_id"][ids] = p2
        data["person_benunit_id"][ids] = [fam[p] for p in p2]
        data["person_household_id"][ids] = [fam[p] for p in p2]
        data["benunit_id"][ids] = f2
        for n in DEFAULT:
            if rng.random() < 0.3:
                for i in base[n]:
                    truth[n][(y, i)] = DEFAULT[n]
                continue
            order = f2 if n == BABIES else p2
            pick = {W: [0, 4000, 8000, 20000], HOME: [0, 3000], WEEKS: [0, 24, 30], FOOD: [0, 28], BABIES: [1, 2, 3], UC: [False, True]}[n]
            here = {i: rng.choice(pick) for i in base[n]}
            for i, v in here.items():
                truth[n][(y, i)] = v
            data.setdefault(n, {})[obs if y != 2026 else "2026"] = [here[i] for i in order]
    data = {n: v for n, v in data.items() if v}
    return data, truth, base


def test_records_in_another_order():
    rng = random.Random(3295)
    forms = ["year"] * 10 + ["month entries"] * 5 + ["month ids"] * 5 + ["both months"] * 5
    made = [records(rng, f) for f in forms]
    years = [2026, 2027, 2028, 2029]
    read = [(n, None) for n in (*DEFAULT, CHARGE)]
    jobs = [dict(dataset=d, years=years, read=read) for d, _, _ in made]
    # Orders that disagree within one year, and the ways to say which holds.
    base = {k: v for k, v in made[0][0].items() if k not in DEFAULT}
    base = {k: {"2026": v["2026"]} for k, v in base.items()}

    def two(ids, obs):
        d = {k: dict(v) for k, v in base.items()}
        for key, order in ids.items():
            d["person_id"][key] = order
        d[W] = {obs: [0, 0, 0, 8000]}
        return dict(dataset=d, years=years, read=read)

    back = [4, 3, 2, 1]
    special = {
        "two months that disagree": two({"2028-05": [1, 2, 3, 4], "2028-06": back}, "2028"),
        "two months that agree": two({"2028-05": back, "2028-06": back}, "2028"),
        "two months that disagree, and the year": two({"2028-05": [1, 2, 3, 4], "2028-06": back, "2028": back}, "2028"),
        "no order for the year": two({}, "2028"),
        "two months that disagree, entry for one of them": two({"2028-05": [1, 2, 3, 4], "2028-06": back}, "2028-06"),
    }
    new, old = run(ROOT, jobs + list(special.values())), run(main_tree(), jobs + list(special.values()))
    lines, count = ["%%%B13/B16"], {}
    for form, (d, truth, base_ids), n, o in zip(forms, made, new, old):
        if "ERR" in n or "ERR" in o:
            lines.append(f"{form}: main {o.get('ERR')} now {n.get('ERR')}")
            continue
        for name in DEFAULT:
            for y in years:
                law = [float(truth[name].get((y, i), DEFAULT[name])) for i in base_ids[name]]
                c = count.setdefault(form, dict(read=0, now_right=0, main_right=0, further=0))
                for a, b, m in zip(law, n[f"{name} {y}"], o[f"{name} {y}"]):
                    c["read"] += 1
                    c["now_right"] += a == b
                    c["main_right"] += a == m
                    if abs(a - b) > abs(a - m):
                        c["further"] += 1
                        lines.append(f"FURTHER {form} {name} {y}: law {a} now {b} main {m}")
        for y in years:
            law = [0.25 * truth[W].get((y, i), 0) for i in base_ids[W]]
            c = count.setdefault(form + " charge", dict(read=0, now_right=0, main_right=0, further=0))
            for a, b, m in zip(law, n[f"{CHARGE} {y}"], o[f"{CHARGE} {y}"]):
                c["read"] += 1
                c["now_right"] += abs(a - b) < 0.01
                c["main_right"] += abs(a - m) < 0.01
                c["further"] += abs(a - b) > abs(a - m) + 0.01
    lines += [f"{k}: {v}" for k, v in count.items()]
    for label, n, o in zip(special, new[len(jobs):], old[len(jobs):]):
        lines.append(f"{label}: main {o.get('ERR') or [o[f'{CHARGE} {y}'] for y in years]} now {n.get('ERR') or [n[f'{CHARGE} {y}'] for y in years]}")
    show(lines[:55])


def scottish(trader=None, partner=None, child=None, home=None, extra=None, preg=True):
    s = {
        "people": {
            "trader": {"age": {"2026": 25}, "self_employment_income": {"2026": 4000}, "hours_worked": {"2026": 1900}, "employment_status": {"2026": "FT_SELF_EMPLOYED"}, **({UC: {"2026": True}} if preg else {}), **(trader or {})},
            "partner": {"age": {"2026": 25}, "employment_income": {"2026": 10000}, "hours_worked": {"2026": 1000}, **(partner or {})},
            "child": {"age": {"2026": 8}, "would_claim_scp": {"2026": True}, **(child or {})},
        },
        "benunits": {"b": {"members": ["trader", "partner", "child"], "would_claim_uc": {"2026": True}}},
        "households": {"h": {"members": ["trader", "partner", "child"], "region": {"2026": "SCOTLAND"}, "rent": {"2026": 0}, "council_tax": {"2026": 1000}, **(home or {})}},
    }
    if extra:
        s["people"]["baby"] = extra
        s["benunits"]["b"]["members"].append("baby")
        s["households"]["h"]["members"].append("baby")
    return s


def test_scottish_family_2027():
    carer = {"uc_is_responsible_carer": {"2027": True}}
    other = {"uc_is_responsible_carer": {"2027": False}}
    cases = {
        "as reported": scottish(),
        "no pregnancy ever entered": scottish(preg=False),
        "pregnancy again in 2027": scottish({UC: {"2026": True, "2027": True}}),
        "trader nominated": scottish(carer, other),
        "trader fewer hours": scottish({"hours_worked": {"2026": 900}}),
        "start-up in 2027": scottish({"uc_is_in_startup_period": {"2027": True}}),
        "baby of 0 in 2027, trader nominated": scottish(carer, other, extra={"age": {"2026": 0, "2027": 0}, "would_claim_scp": {"2026": True}}),
        "baby of 0 in 2027, default nominee": scottish(extra={"age": {"2026": 0, "2027": 0}, "would_claim_scp": {"2026": True}}),
        "baby of 1 in 2027, trader nominated": scottish(carer, other, extra={"age": {"2026": 0, "2027": 1}, "would_claim_scp": {"2026": True}}),
        "trader earns the floor": scottish({"self_employment_income": {"2026": 4000, "2027": 24000}}),
        "rent 9,600": scottish(home={"rent": {"2026": 9600}}),
        "rent 9,600, trader nominated": scottish(carer, other, home={"rent": {"2026": 9600}}),
    }
    fam = ["universal_credit", "scottish_child_payment", "council_tax_benefit", "household_net_income"]
    detail = ["uc_mif_applies", "uc_is_responsible_carer", "uc_expected_hours", "uc_minimum_income_floor_gross", "uc_minimum_income_floor_income_tax",
              "uc_minimum_income_floor_national_insurance", "uc_minimum_income_floor", "uc_individual_earned_income_before_mif", "uc_individual_earned_income",
              "uc_standard_allowance", "uc_child_element", "uc_maximum_amount", "uc_work_allowance", "uc_earned_income", "employment_income", "self_employment_income"]
    pars = ["gov.hmrc.minimum_wage.non_apprentice[3].amount", "gov.hmrc.minimum_wage.non_apprentice[4].amount", "gov.hmrc.income_tax.allowances.personal_allowance.amount",
            "gov.dwp.universal_credit.means_test.reduction_rate", "gov.dwp.universal_credit.means_test.work_allowance.without_housing",
            "gov.dwp.universal_credit.means_test.work_allowance.with_housing", "gov.dwp.universal_credit.elements.child.amount",
            "gov.dwp.universal_credit.work_requirements.default_expected_hours", "gov.hmrc.national_insurance.class_2.flat_rate"]
    jobs = [dict(situation=s, years=[2026, 2027], read=[(n, "household") for n in fam] + [(n, None) for n in detail], parameters=pars if i == 0 else []) for i, s in enumerate(cases.values())]
    new, old = run(ROOT, jobs), run(main_tree(), jobs)
    lines = ["%%%Scottish family 2027: main -> now"]
    for label, n, o in zip(cases, new, old):
        if "ERR" in n or "ERR" in o:
            lines.append(f"{label}: main {o.get('ERR')} now {n.get('ERR')}")
            continue
        lines.append(f"{label}: " + "; ".join(f"{k} {o[k + ' 2027'][0]} -> {n[k + ' 2027'][0]}" for k in fam))
    for label in ("as reported", "trader nominated"):
        i = list(cases).index(label)
        lines.append(f"DETAIL {label}: " + "; ".join(f"{k} {new[i][k + ' 2027']}" for k in detail))
    lines.append("DETAIL main, as reported: " + "; ".join(f"{k} {old[0][k + ' 2027']}" for k in detail))
    lines.append("PARAMETERS " + "; ".join(f"{k[1:]} {v}" for k, v in new[0].items() if k[0] == "@" and k.endswith("2027")))
    show(lines)


def test_left_blank():
    """Facts that come back in a second year: left blank, and entered."""
    def one(facts, region="SCOTLAND", **person):
        return {"people": {"a": {"age": {"2025": 30}, **{k: {"2025": v} for k, v in person.items()}, **{k: v for k, v in facts.items() if k != BABIES}}},
                "benunits": {"a": {"members": ["a"], "would_claim_uc": {"2025": True}, **{k: v for k, v in facts.items() if k == BABIES}}},
                "households": {"a": {"members": ["a"], "region": {"2025": region}, "rent": {"2025": 0}, "council_tax": {"2025": 0}}}}

    trade = dict(self_employment_income=4000, hours_worked=1900, employment_status="FT_SELF_EMPLOYED")
    cases = {
        "Wales 20,000 twice, blank": one({W: {"2025": 20000}}, "WALES", employment_income=24000),
        "Wales 20,000 twice, entered": one({W: {"2025": 20000, "2026": 20000}}, "WALES", employment_income=24000),
        "Wales 20,000 once, nothing after": one({W: {"2025": 20000, "2026": 0}}, "WALES", employment_income=24000),
        "Wales 3,088 twice, blank": one({W: {"2025": 3088}}, "WALES", employment_income=24000),
        "26 weeks and food twice, blank": one({WEEKS: {"2025": 26}, FOOD: {"2025": 28}}),
        "26 weeks and food twice, entered": one({WEEKS: {"2025": 26, "2026": 26}, FOOD: {"2025": 28, "2026": 28}}),
        "twins twice, blank": one({WEEKS: {"2025": 26}, BABIES: {"2025": 2}}),
        "twins twice, entered": one({WEEKS: {"2025": 26, "2026": 26}, BABIES: {"2025": 2, "2026": 2}}),
        "UC exemption twice, blank": one({UC: {"2025": True}}, "WALES", **trade),
        "UC exemption twice, entered": one({UC: {"2025": True, "2026": True}}, "WALES", **trade),
    }
    read = [(CHARGE, None), (GRANT, None), ("best_start_foods", "household"), ("universal_credit", "household"), ("household_net_income", "household")]
    jobs = [dict(situation=s, years=[2025, 2026, 2027], read=read) for s in cases.values()]
    new, old = run(ROOT, jobs), run(main_tree(), jobs)
    lines = ["%%%Left blank: 2025, 2026, 2027"]
    for label, n, o in zip(cases, new, old):
        lines.append(f"{label}: " + (n.get("ERR") or "; ".join(f"{k} main {[o[f'{k} {y}'][0] for y in (2025, 2026, 2027)]} now {[n[f'{k} {y}'][0] for y in (2025, 2026, 2027)]}" for k, _ in read[:4] if any(o[f"{k} {y}"][0] for y in (2025, 2026, 2027)))))
    show(lines)
