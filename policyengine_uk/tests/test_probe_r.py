import base64
import zlib

import numpy as np

from policyengine_uk import CountryTaxBenefitSystem, Simulation

AREA = {
    "M": ("LONDON", "MERTON"),
    "N": ("LONDON", "NEWHAM"),
    "K": ("LONDON", "KINGSTON_UPON_THAMES"),
    "W": ("LONDON", "WESTMINSTER"),
    "C": ("WALES", "CARDIFF"),
    "G": ("SCOTLAND", "GLASGOW_CITY"),
}
OUT = [
    "council_tax_reduction_working_age_childcare_deduction",
    "council_tax_reduction_working_age_earnings_disregard",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction",
]


def show(tag, data):
    code = base64.b64encode(zlib.compress(data, 9)).decode()
    lines = [f"PACK {tag} {code[i:i + 360]}" for i in range(0, len(code), 360)]
    raise AssertionError("\n" + "\n".join(lines))


def build(rows, year, **kw):
    people, bens, homes = {}, {}, {}
    for h, (area, members, ben) in enumerate(rows):
        names = []
        for i, m in enumerate(members):
            n = f"p{h}_{i}"
            people[n] = {k: {year: v} for k, v in m.items()}
            names.append(n)
        b = {"would_claim_uc": False, "would_claim_council_tax_reduction": True, **ben}
        home = {k: b.pop(k) for k in ("savings", "council_tax") if k in b}
        home.setdefault("council_tax", 1500)
        bens[f"b{h}"] = {"members": names, **{k: {year: v} for k, v in b.items()}}
        homes[f"h{h}"] = {
            "members": names,
            "region": {year: AREA[area][0]},
            "local_authority": {year: AREA[area][1]},
            **{k: {year: v} for k, v in home.items()},
        }
    return Simulation(
        situation={"people": people, "benunits": bens, "households": homes}, **kw
    )


def table(rows, labels, year, **kw):
    sim = build(rows, year, **kw)
    cols = [np.asarray(sim.calculate(v, year)) for v in OUT]
    lines = ["%s %s" % (year, kw and "reform" or "") + " | deduction disregard income amount CTR"]
    for i, label in enumerate(labels):
        lines.append(label + " | " + " ".join(f"{c[i]:.2f}" for c in cols))
    return lines


def lone(area, child, pay=19000, hours=25, age=40, ben=None, **more):
    return (area, [{"age": age, "employment_income": pay, "weekly_hours": hours, **more}, child], ben or {})


def test_named():
    rows, labels = [], []

    def add(label, row):
        labels.append(label)
        rows.append(row)

    six = {"months_since_last_birthday": 6}
    for a in "MKN":
        add(f"{a} 15+6", lone(a, {"age": 15, **six, "childcare_expenses": 2600}))
        add(f"{a} 15.5", lone(a, {"age": 15.5, "childcare_expenses": 2600}))
    up = {"current_education": "UPPER_SECONDARY", "childcare_expenses": 2600}
    for pay in (19000, 26000):
        add(f"M blind 16+6 {pay}", lone("M", {"age": 16, **six, "is_blind": True, **up}, pay=pay))
        add(f"M blind 16.5 {pay}", lone("M", {"age": 16.5, "is_blind": True, **up}, pay=pay))
    pip = {"pip_dl_category": "STANDARD", "is_disabled_for_benefits": True}
    couple = [{"age": 38, "employment_income": 26000, "weekly_hours": 16, **pip}, {"age": 39}, {"age": 12}]
    add("M P3 couple", ("M", couple, {}))
    for pension in (10000, 9900):
        for age in ({"age": 15, **six}, {"age": 15.5}):
            parent = {"age": 40, "self_employment_income": 2600, "private_pension_income": pension, "weekly_hours": 16}
            add(f"M exception pension {pension} {age}", ("M", [parent, {**age, "childcare_expenses": 500}], {}))
    add("BODY family", lone("M", {"age": 3, "childcare_expenses": 9000}, age=35))
    add("BODY family no care", lone("M", {"age": 3}, age=35))
    add("born 1 Jan 2011", lone("M", {"age": 15, "months_since_last_birthday": 9.16, "childcare_expenses": 2600}, age=35))
    add("16+0 (15 Sept birthday)", lone("M", {"age": 16, "months_since_last_birthday": 0.7, **up}, age=35))
    for e in (9100, 9100.01, 9099.99, 0, -500):
        add(f"M charge {e}", lone("M", {"age": 3, "childcare_expenses": e}))
    for h in (15.99, 16):
        add(f"M hours {h}", lone("M", {"age": 3, "childcare_expenses": 5000}, hours=h))
    add("M care on parent, child 15.5", lone("M", {"age": 15.5}, childcare_expenses=2600))
    add("M care on parent, child 16.5", lone("M", {"age": 16.5, "current_education": "UPPER_SECONDARY"}, childcare_expenses=2600))
    two = [{"age": 40, "employment_income": 24000, "weekly_hours": 30}, {"age": 15.5, "childcare_expenses": 10000}, {"age": 4.5, "childcare_expenses": 5000}]
    add("M two children 15.5, 4.5", ("M", two, {}))
    add("M 15.5 UC", lone("M", {"age": 15.5, "childcare_expenses": 2600}, ben={"would_claim_uc": True}))
    # covers 17.10 exactly: 2,600 + 2,189.20 = 4,789.20
    for pay in (4789.19, 4789.20, 4789.21):
        add(f"M exact {pay}", lone("M", {"age": 15.5, "childcare_expenses": 2600}, pay=pay, hours=16))
    for age in (14.99, 15.0, 15.0001, 15.9999, 15.99999, 16.0001, 16.9999, 17.0):
        for blind in (False, True):
            add(f"M age {age} blind={blind}", lone("M", {"age": age, "is_blind": blind, **up}))
    text = table(rows, labels, 2026)
    some = [i for i, x in enumerate(labels) if x[2:4] == "15" or "exception" in x]
    for year in (2022, 2023, 2024, 2025, 2027):
        text += table([rows[i] for i in some], [labels[i] for i in some], year)
    show("named", "\n".join(text).encode())


def test_reform():
    d = "gov.local_authorities.merton.council_tax_reduction.working_age.earnings_disregard."
    text = []
    for change in (
        {d + "childcare_last_age": {"2026-04-01": 14}},
        {d + "childcare_last_age": {"2026-04-01": 16}},
        {d + "childcare_one_child": {"2026-04-01": 10}},
    ):
        rows = [
            lone("M", {"age": a, "current_education": "UPPER_SECONDARY", "childcare_expenses": 2600})
            for a in (14.5, 15.5, 16.5)
        ]
        text.append(str(change))
        text += table(rows, ["14.5", "15.5", "16.5"], 2026, reform=change)
    show("reform", "\n".join(text).encode())


def random_rows(year, n=1500):
    r = np.random.default_rng(year)
    rows = []
    for _ in range(n):
        area = r.choice(list("MNKMNKMNKWCG"))
        adults = []
        for _ in range(r.choice([1, 2])):
            a = {"age": int(r.integers(30, 60)), "weekly_hours": int(r.choice([0, 10, 16, 25, 30, 38]))}
            if a["weekly_hours"]:
                a[str(r.choice(["employment_income", "self_employment_income"]))] = float(r.choice([2600, 4000, 7000, 11000, 16000, 19000, 26000]))
            if r.random() < 0.3:
                a["private_pension_income"] = float(r.choice([3000, 9900, 14000]))
            if r.random() < 0.15:
                a.update(pip_dl_category="STANDARD", is_disabled_for_benefits=True)
            adults.append(a)
        kids = []
        for _ in range(r.integers(1, 4)):
            c = {"age": float(r.choice([1, 4.5, 9, 14, 14.5, 15, 15.3, 15.5, 16, 16.5, 17.5]))}
            if c["age"] >= 16:
                c["current_education"] = "UPPER_SECONDARY"
            if r.random() < 0.25:
                c["is_blind"] = True
            if r.random() < 0.7:
                c["childcare_expenses"] = float(r.choice([500, 1300, 2600, 9100, 12000]))
            kids.append(c)
        if r.random() < 0.1:
            adults[0]["childcare_expenses"] = 2000.0
        ben = {"would_claim_uc": bool(r.random() < 0.15), "council_tax": float(r.choice([1200, 1500, 2600]))}
        if r.random() < 0.2:
            ben["savings"] = 9000.0
        rows.append((area, adults + kids, ben))
    return rows


def packed(year):
    x = build(random_rows(year), year).calculate("council_tax_reduction", year)
    pence = np.round(np.asarray(x, float) * 100).astype("<i4")
    show(str(year), pence.tobytes())


def test_pack_2026():
    packed(2026)


def test_pack_2024():
    packed(2024)
