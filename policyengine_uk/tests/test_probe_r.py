import numpy as np
from policyengine_uk import CountryTaxBenefitSystem, Simulation

Y = 2026
AREAS = [
    ("LONDON", "MERTON"),
    ("LONDON", "NEWHAM"),
    ("LONDON", "KINGSTON_UPON_THAMES"),
    ("LONDON", "WESTMINSTER"),
    ("SOUTH_EAST", "OXFORD"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "GLASGOW_CITY"),
]


def build(fraction, year):
    people, bens, homes, labels, owner = {}, {}, {}, [], []

    def add(key, label, members, ben, area):
        names = []
        for i, m in enumerate(members):
            n = f"{key}_{i}"
            people[n] = {k: {year: v} for k, v in m.items()}
            names.append(n)
            owner.append(len(labels))
        bens[key] = {"members": names, **{k: {year: v} for k, v in ben.items()}}
        homes[key] = {
            "members": names,
            "region": {year: area[0]},
            "local_authority": {year: area[1]},
            "council_tax": {year: 1500},
            "rent": {year: 9000},
        }
        labels.append(label)

    def age(n):
        return {"age": n + fraction, "months_since_last_birthday": 6}

    for a in AREAS:
        for n in range(20):
            for uc in (False, True):
                for blind in (False, True):
                    child = {**age(n), "childcare_expenses": 2600, "is_blind": blind}
                    if n >= 16:
                        child["current_education"] = "UPPER_SECONDARY"
                    parent = {"age": 45, "months_since_last_birthday": 6}
                    parent.update(employment_income=19000, weekly_hours=25)
                    ben = {
                        "would_claim_uc": uc,
                        "would_claim_council_tax_reduction": True,
                    }
                    if not uc:
                        parent["housing_benefit_reported"] = 1
                    key = f"c{len(labels)}"
                    add(key, f"{a[1]} child {n} uc={uc} blind={blind}", [parent, child], ben, a)
    for a in AREAS[:1] + AREAS[-2:]:
        for n in range(20):
            parent = {"age": 45, "months_since_last_birthday": 6, "income_support_reported": 1, "weekly_hours": 0}
            add(f"i{len(labels)}", f"{a[1]} IS child {n}", [parent, age(n)], {"would_claim_uc": False}, a)
        for n in range(16, 90):
            one = {**age(n), "employment_income": 9000, "weekly_hours": 25}
            add(f"a{len(labels)}", f"{a[1]} adult {n}", [one], {"would_claim_uc": n % 2 == 0}, a)
    return Simulation(situation={"people": people, "benunits": bens, "households": homes}), labels, owner


def compare(year):
    whole, labels, owner = build(0, year)
    part, _, _ = build(0.5, year)
    out = []
    system = CountryTaxBenefitSystem()
    skipped = 0
    for name, v in sorted(system.variables.items()):
        if str(v.definition_period).lower() != "year" or name == "age":
            continue
        try:
            x = np.asarray(whole.calculate(name, year))
            y = np.asarray(part.calculate(name, year))
        except Exception:
            skipped += 1
            continue
        if x.dtype.kind in "fiub":
            differ = np.abs(x.astype(float) - y.astype(float)) > 0.01
        else:
            differ = x != y
        if differ.any() and not name.endswith("_age") and "decile" not in name:
            if v.entity.key == "person":
                where_ = np.array(owner)
            else:
                where_ = np.arange(len(x))
            i = np.flatnonzero(differ)
            some = "; ".join(f"{labels[where_[j]]}: {x[j]} v {y[j]}" for j in i[[0, len(i) // 2, -1]])
            out.append(f"{name} [{len(i)}] {some}")
    return out, skipped


def test_every_variable_2026():
    out, skipped = compare(2026)
    assert not out, f"skipped {skipped}\n" + "\n".join(out)


def test_every_variable_2024():
    out, skipped = compare(2024)
    assert not out, f"skipped {skipped}\n" + "\n".join(out)
