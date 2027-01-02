"""Drawn families and the law's answer for each, without the model."""
import random

GB = ["NORTH_EAST", "LONDON", "WALES", "SCOTLAND"]
WHEN = [2018, 2019, 2020, 2021, 2022, "2021-06", "2022-03", "2022-06", "2022-07", "2022-08", "2022-11"]
NAMES = ["would_claim_uc", "would_claim_uc", "claims_universal_credit", "uc_migration_claim",
         "uc_migration_from_tax_credits", "universal_credit_reported", "claims_uc_at_legacy_closure"]


def year_of(when):
    return int(str(when)[:4])


def draw(seed):
    r = random.Random(f"c4089-{seed}")
    f = {"id": seed, "region": r.choice(GB + ["NORTHERN_IRELAND"] * 3)}
    f["claims"] = [] if r.random() < 0.15 else sorted(
        {(str(r.choice(WHEN)), r.choice(NAMES)) for _ in range(1 if r.random() < 0.8 else 2)})
    first = min([year_of(w) for w, _ in f["claims"]] or [2022])
    def adult():
        k = r.random()
        if k < 0.55:
            a = r.randint(31, 60)
        elif k < 0.8 or first < 2021:
            a = r.randint(73, 82)
        else:
            a = r.randint(66, 72)
        return {"age24": a, "student": r.random() < 0.45, "entry": r.choice([2018, 2024, 2024])}
    f["adults"] = [adult() for _ in range(1 if r.random() < 0.5 else 2)]
    f["kids"] = [{"age24": r.randint(1, 12), "dob": r.random() < 0.3} for _ in range(r.randint(1, 2))] if r.random() < 0.4 else []
    f["report"] = None if r.random() < 0.08 else r.choice([2016, 2017, 2018])
    f["ctc"] = bool(f["kids"]) and r.random() < 0.5
    f["later_report"] = r.random() < 0.08
    f["answer"] = r.choice([None, False, False, True] if r.random() < 0.3 else [None, False])
    f["mixed_order"] = r.random() < 0.5
    return f


def situation(families):
    people, units, homes = {}, {}, {}
    for n, f in enumerate(families):
        names = []
        years = sorted({year_of(w) for w, _ in f["claims"]})
        for i, a in enumerate(f["adults"]):
            name = f"f{f['id']}a{i}"
            e = a["entry"]
            people[name] = p = {"age": {y: a["age24"] - (2024 - y) for y in ([2018] if e == 2018 else [2023, 2024])}}
            if a["student"]:
                p["current_education"] = {y: "TERTIARY" for y in years}
                p["is_in_full_time_education"] = {y: True for y in years}
            names.append(name)
        w = people[names[0]]
        w["weekly_hours"] = {2023: 31, 2024: 31}
        w["self_employment_income"] = {2023: 4800, 2024: 4800}
        if f["report"]:
            w["working_tax_credit_reported"] = {f["report"]: 1800}
            if f["ctc"]:
                w["child_tax_credit_reported"] = {f["report"]: 2400}
            if f["later_report"]:
                w["working_tax_credit_reported"][2023] = 2000
        for i, k in enumerate(f["kids"]):
            name = f"f{f['id']}k{i}"
            people[name] = p = {"age": {2023: max(k["age24"] - 1, 0), 2024: k["age24"]}}
            if k["dob"]:
                p["date_of_birth"] = {2024: (2024 - k["age24"]) * 10000 + 615}
            names.append(name)
        unit = {"uc_reported_capital": {2023: 0, 2024: 0}, "would_claim_pc": {2023: False, 2024: False}}
        if len(f["adults"]) == 2:
            unit["is_couple"] = {y: True for y in range(2018, 2025)}
        for when, name in f["claims"]:
            when = int(when) if len(when) == 4 else when
            if name == "universal_credit_reported":
                w.setdefault(name, {})[when] = 500
            else:
                unit.setdefault(name, {})[when] = "QUALIFYING" if name == "uc_migration_claim" else True
        if f["answer"] is not None:
            unit.setdefault("would_claim_uc", {})[2024] = f["answer"]
        if f["mixed_order"]:
            names = names[::-1]
        unit["members"] = names
        units[f"u{f['id']}"] = unit
        h = homes.setdefault(f"h{n // 2}", {"members": []})
        h["members"] = h["members"] + names
        # Two families in a home share the first one's region.
        h.setdefault("region", {2018: f["region"]})
        h.setdefault("tenure_type", {2018: "OWNED_OUTRIGHT"})
        f["home_region"] = h["region"][2018]
    return {"people": people, "benunits": units, "households": homes}


def ends(f, when, name):
    """Whether this claim ended the award, by the law."""
    y = year_of(when)
    ages = [a["age24"] - (2024 - y) for a in f["adults"]]
    old = [x >= 66 for x in ages]
    if all(old):
        return False
    ni = f["home_region"] == "NORTHERN_IRELAND"
    month = int(when[5:]) if len(when) > 4 else 12
    any_claim = (y, month) >= ((2022, 8) if ni else (2022, 7))
    if any_claim or name == "universal_credit_reported":
        return True
    def born(k):
        b = 2024 - k["age24"]
        return (b * 10000 + 615 < (y + 1) * 10000 + 406) if k["dob"] else b <= y
    child = any(born(k) for k in f["kids"])
    mixed = any(old) and not all(old)
    return any(not o and (not a["student"] or child or name == "claims_uc_at_legacy_closure")
               for o, a in zip(old, f["adults"]))


def wtc(f, year):
    """Working Tax Credit by the law, a day's parts rounded up."""
    if not f["report"]:
        return 0.0
    if year == 2024 and f["answer"] and any(a["age24"] < 66 for a in f["adults"]):
        return 0.0
    if not (f["later_report"]):
        if any(ends(f, w, n) for w, n in f["claims"]):
            return 0.0
    day, days = ((6.23 + 2.60, 6.40), 366) if year == 2023 else ((6.68 + 2.79, 6.85), 365)
    return round((day[0] + day[1] * (len(f["adults"]) == 2 or bool(f["kids"]))) * days, 4)
