"""Throwaway figures for a check. Not part of any change."""

import time

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

PLA, ADG = "parents_learning_allowance", "adult_dependants_grant"
COURSE = {"current_education": "TERTIARY", "maintenance_loan_in_higher_education": True}
PARENT = {**COURSE, "is_parent": True}
SCHOOL = {"age": 17, "current_education": "UPPER_SECONDARY"}
OTHER = {"adult_dependants_grant_has_other_adult_dependant": True}


def build(homes, year=2026, reform=None):
    """A home is (list of units, home inputs); a unit is (members, inputs)."""
    people, units, households, first = {}, {}, {}, []
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for h, (us, hin) in enumerate(homes):
        everyone = []
        for u, (members, uin) in enumerate(us):
            names = [f"p{h}_{u}_{m}" for m in range(len(members))]
            for name, m in zip(names, members):
                people[name] = d({"age": 40, **m})
            units[f"b{h}_{u}"] = {"members": names, **d(uin)}
            everyone += names
        first.append(everyone[0])
        households[f"h{h}"] = {"members": everyone, **d({"region": "LONDON", **hin})}
    order = {n: i for i, n in enumerate(people)}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": households},
        reform=reform,
    )
    sim.first = np.array([order[n] for n in first])
    return sim


def one(*members, unit=None, **home):
    return ([(list(members), unit or {})], home)


def get(sim, name, year=2026):
    return np.asarray(sim.calculate(name, year, map_to="person"), dtype=float)[
        sim.first
    ]


def show(lines):
    pytest.fail("\n".join(lines), pytrace=False)


def f(x):
    return " ".join(f"{v:.2f}" for v in x)


def test_a_report():
    kid, young = {**SCHOOL, "employment_income": 15_000}, {"age": 5}
    st = {**PARENT}
    m = {**st, "maintenance_income": 15_000}
    twelve = {**SCHOOL, "employment_income": 12_000}
    homes = [
        one(st, young, kid),
        one(st, young, {**kid, "esa_contrib_reported": 2_000}),
        one(st, young, {**twelve, "esa_contrib_reported": 2_000}),
        one(m, {**young, "lump_sum_income": 900}),
        one(m, {**young, "self_employment_income": 900}),
        one(m, {**young, "tax_free_savings_income": 900}),
        one(m, {**young, "individual_savings_account_dividend_income": 900}),
        one(st, {**twelve, "ni_class_3": 500}),
        one(st, {**twelve, "trading_loss": 700}),
        one(
            st,
            {
                "employment_income": 15_000 * 0,
                "self_employment_income": 15_000,
                "loss_relief": 3_000,
            },
            young,
        ),
    ]
    s = build(homes)
    entered = build(
        [one(st, {**twelve, "statutory_sick_pay": 1_000, "national_insurance": 34.40})]
    )
    out = [
        "REPORT inc " + f(get(s, "student_support_dependants_income")),
        "REPORT pla " + f(get(s, PLA)),
        "REPORT adg " + f(get(s, ADG)),
        "REPORT NI entered " + f(get(entered, "student_support_dependants_income")),
    ]
    # Sch. 4 other edges.
    ch = [
        one(st, {**young}, unit={}),
        one({**st, "savings_interest_income": 40_926.00}, young),
        one({**st, "savings_interest_income": 40_934.73}, young),
        one({**st, "dividend_income": 50_000}, {**young, "childcare_expenses": 12_000}),
        one(
            {
                **st,
                "dividend_income": 100_000,
                "childcare_grant_assessed_dependants_income": 0,
            },
            {"age": 5, "childcare_expenses": 15_000},
        ),
        one({**st, "savings_interest_income": 70_000, **OTHER}, young),
        one({**st, "savings_interest_income": -5_000}, young),
        one(
            {**st, "self_employment_income": -5_000, "savings_interest_income": 50_000},
            young,
        ),
        one({**st, "maintenance_income": -900}, {**young, "lump_sum_income": -500}),
        one(
            {
                **st,
                "employee_pension_contributions": 5_000,
                "employment_income": 20_000,
                "savings_interest_income": 50_000,
            },
            young,
        ),
        one(
            {
                **st,
                "personal_pension_contributions": 5_000,
                "employment_income": 20_000,
                "savings_interest_income": 50_000,
            },
            young,
        ),
        one(
            {
                **st,
                "personal_pension_contributions": 5_000,
                "savings_interest_income": 50_000,
            },
            young,
        ),
    ]
    s = build(ch)
    t = build([one(st, {**SCHOOL, "taxable_self_employment_income": 20_000})])
    out.append("CHILD taxable only " + f(get(t, PLA)))
    out += [
        f"EDGE {n} " + f(get(s, n))
        for n in (PLA, ADG, "childcare_grant", "student_support_contribution")
    ]
    show(out)


def tot(p):
    """Total income at Step 1, less pension contributions, by hand."""
    g = lambda k: p.get(k, 0)
    return max(
        0,
        g("employment_income")
        + g("benefits_in_kind")
        + g("self_employment_income")
        + g("savings_interest_income")
        + g("dividend_income")
        + g("private_pension_income")
        + g("property_income")
        - g("employee_pension_contributions")
        - g("personal_pension_contributions"),
    )


def kid_net(c):
    g = lambda k: c.get(k, 0)
    counted = sum(
        g(k)
        for k in (
            "employment_income",
            "statutory_maternity_pay",
            "benefits_in_kind",
            "private_pension_income",
            "savings_interest_income",
            "dividend_income",
            "lump_sum_income",
            "maintenance_income",
            "tax_free_savings_income",
            "private_transfer_income",
        )
    )
    ni = 0.08 * max(0, g("employment_income") + g("statutory_maternity_pay") - 12_570)
    tax = 0.2 * max(
        0,
        g("employment_income")
        + g("statutory_maternity_pay")
        + g("benefits_in_kind")
        + g("private_pension_income")
        - 12_570,
    )
    return counted - ni - tax


def draw(rng, n):
    a = lambda hi, share: round(rng.uniform(0, hi), 2) if rng.random() < share else 0

    def adult(age, pay, other):
        w = a(pay, 0.7)
        prof = 1_100 + a(30_000, 1) if rng.random() < 0.25 else 0
        return {
            "age": int(age),
            "employment_income": w,
            "self_employment_income": prof,
            "loss_relief": a(prof, 0.4),
            "trading_loss": 0 if prof else a(6_000, 0.2),
            "savings_interest_income": a(other, 0.4),
            "dividend_income": a(other, 0.3),
            "private_pension_income": a(other, 0.15),
            "benefits_in_kind": a(3_000, 0.15),
            "property_income": 1_100 + a(other, 1) if rng.random() < 0.15 else 0,
            "employee_pension_contributions": a(w / 4, 0.3),
            "personal_pension_contributions": a(w / 4, 0.2),
            "ni_class_3": a(900, 0.1),
        }

    def child():
        return {
            **SCHOOL,
            "employment_income": a(18_000, 0.3),
            "statutory_maternity_pay": a(2_000, 0.1),
            "benefits_in_kind": a(1_500, 0.1),
            "private_pension_income": a(3_000, 0.1),
            "savings_interest_income": a(450, 0.3),
            "dividend_income": a(450, 0.2),
            "lump_sum_income": a(3_000, 0.2),
            "maintenance_income": a(3_000, 0.1),
            "tax_free_savings_income": a(500, 0.2),
            "private_transfer_income": a(900, 0.1),
            "esa_contrib_reported": a(4_000, 0.25),
            "statutory_sick_pay": a(3_000, 0.25),
            "ni_class_3": a(500, 0.1),
            "trading_loss": a(500, 0.1),
            "maintenance_expenses": a(500, 0.1),
        }

    homes, law, kind = [], [], []
    for _ in range(n):
        k = rng.choice(["own", "own", "own", "in_unit", "apart"])
        hi = float(rng.choice([8_000, 30_000, 90_000]))
        units = []
        if k == "own":
            student = {**PARENT, **adult(rng.choice([22, 24, 25, 31, 45]), 40_000, hi)}
            student["maintenance_income"] = a(6_000, 0.2)
            partner = (
                adult(rng.choice([23, 26, 40, 62]), 16_000, 6_000)
                if rng.random() < 0.6
                else None
            )
            two = partner is not None and rng.random() < 0.2
            if two:
                partner.update(COURSE)
            if partner:
                partner["is_parent"] = True
            married = partner is not None and bool(rng.random() < 0.6)
            kids = [child() for _ in range(rng.integers(1, 4))]
            has_other = rng.random() < 0.3
            other = round(rng.uniform(0, 3_796), 2) if has_other else 0
            if has_other:
                student.update(OTHER, adult_dependants_grant_other_adult_income=other)
            counts = partner is not None and (married or student["age"] >= 25)
            pi = max(0, tot(partner) - 1_130 * two) if counts else 0
            inc = pi + sum(map(kid_net, kids)) + student["maintenance_income"] + other
            own = max(
                0,
                tot(student)
                - student["employment_income"]
                - student["benefits_in_kind"],
            )
            hh = own + pi - 1_130 * len(kids)
            both = two and counts and (married or partner["age"] >= 25)
            adult_ok = has_other or (partner is not None and student["age"] >= 25)
            units.append(
                (
                    [student] + ([partner] if partner else []) + kids,
                    {"is_married": married},
                )
            )
            if rng.random() < 0.3:
                units.append(
                    (
                        [adult(rng.choice([24, 45, 70]), 60_000, 9_000)],
                        {"is_married": False},
                    )
                )
            pla_ok, adg_known = True, not two
        else:
            sa = int(rng.choice([18, 21, 24]))
            student = {**COURSE, **OTHER, **adult(sa, 9_000, 9_000)}
            other = a(3_796, 0.5)
            student["adult_dependants_grant_other_adult_income"] = other
            mum = adult(sa + rng.integers(20, 35), 70_000, hi)
            dad = (
                adult(sa + rng.integers(20, 35), 70_000, hi)
                if rng.random() < 0.6
                else None
            )
            sibs = [child() for _ in range(rng.integers(0, 3))]
            for p in (mum, dad):
                if p:
                    p["is_parent"] = True
            parents = [mum] + ([dad] if dad else [])
            inc, own = (
                other,
                max(
                    0,
                    tot(student)
                    - student["employment_income"]
                    - student["benefits_in_kind"],
                ),
            )
            hh = own + sum(map(tot, parents)) - 1_130 * len(sibs)
            both, adult_ok, pla_ok, adg_known, married = (
                False,
                True,
                False,
                True,
                dad is not None,
            )
            if k == "in_unit":
                units.append(([student] + parents + sibs, {"is_married": married}))
            else:
                units += [
                    ([student], {"is_married": False}),
                    (parents + sibs, {"is_married": married}),
                ]
        steps = min(6_210, max(0, round((hh - 39_796) * 100)) // 873) / (
            2 if both else 1
        )
        adg0 = 3_545 - max(0, inc - 8_746) / 2 if adult_ok and inc <= 15_835.98 else 0
        pla0 = (
            max(50, 2_024 - max(0, inc - 14_910) / 2)
            if pla_ok and inc <= 18_957.98
            else 0
        )
        left = max(0, steps - adg0)
        law.append(
            (
                max(min(pla0, 50), pla0 - left) if adg_known else np.nan,
                max(0, adg0 - steps) if adg_known else np.nan,
                inc,
                steps,
            )
        )
        homes.append((units, {}))
        kind.append(k)
    return homes, np.array(law), np.array(kind)


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_b_draws(seed):
    rng = np.random.default_rng(seed)
    homes, law, kind = draw(rng, 400)
    s = build(homes)
    pla, adg = get(s, PLA), get(s, ADG)
    inc, con = (
        get(s, "student_support_dependants_income"),
        get(s, "student_support_contribution"),
    )
    ml = get(s, "maintenance_loan_household_income")
    parent, age = get(s, "is_parent"), get(s, "age")
    couple, oth = (
        get(s, "is_couple"),
        get(s, "adult_dependants_grant_has_other_adult_dependant"),
    )
    mpla = 2_024 * (parent > 0) * (ml < 18_957.98)
    madg = 3_545 * (((couple > 0) & (age >= 25)) | (oth > 0)) * (ml < 15_835.98)
    out = []
    for name, got, want, main in (
        ("pla", pla, law[:, 0], mpla),
        ("adg", adg, law[:, 1], madg),
    ):
        ok = ~np.isnan(want)
        bad = ok & (np.abs(got - want) > 0.03)
        worse = ok & (np.abs(got - want) > np.abs(main - want) + 0.03)
        out.append(
            f"DRAW {seed} {name} n={ok.sum()} paid={np.sum(want[ok] > 0)} differ={bad.sum()} worse_than_main={worse.sum()} kinds={[(k, int((bad & (kind == k)).sum())) for k in ('own', 'in_unit', 'apart')]}"
        )
        for i in np.where(bad)[0][:4]:
            out.append(
                f"  {i} {kind[i]} got={got[i]:.2f} law={want[i]:.2f} main={main[i]:.0f} inc={inc[i]:.2f}/{law[i, 2]:.2f} con={con[i]:.1f}/{law[i, 3]:.1f}"
            )
            out.append(
                "   "
                + str(
                    [
                        {
                            k: v
                            for k, v in m.items()
                            if v and k not in ("current_education",)
                        }
                        for u in homes[i][0]
                        for m in u[0]
                    ]
                )[:380]
            )
    show(out)


MIX = [
    one(
        {
            **PARENT,
            "savings_interest_income": 45_000,
            "self_employment_income": 9_000,
            "loss_relief": 2_000,
        },
        {
            "is_parent": True,
            "employment_income": 9_000,
            "employee_pension_contributions": 500,
            "dividend_income": 3_000,
        },
        {
            **SCHOOL,
            "employment_income": 13_500,
            "statutory_sick_pay": 900,
            "esa_contrib_reported": 1_500,
        },
        unit={"is_married": True},
    ),
    one(
        PARENT,
        {
            **SCHOOL,
            "employment_income": 14_000,
            "savings_interest_income": 5_000,
            "statutory_sick_pay": 900,
        },
        unit={"is_married": False},
    ),
    one(
        {**PARENT, "age": 24},
        {"age": 26, "is_parent": True, "employment_income": 17_000},
        {"age": 2},
        unit={"is_married": False},
    ),
    (
        [
            (
                [{**COURSE, **OTHER, "age": 20, "savings_interest_income": 900}],
                {"is_married": False},
            ),
            (
                [
                    {
                        "age": 48,
                        "is_parent": True,
                        "self_employment_income": 40_000,
                        "loss_relief": 9_000,
                        "personal_pension_contributions": 2_000,
                    },
                    {"age": 45, "is_parent": True, "employment_income": 12_000},
                    {**SCHOOL, "employment_income": 3_000},
                ],
                {"is_married": True},
            ),
        ],
        {},
    ),
    one(
        {**COURSE, **OTHER, "age": 20},
        {"age": 60, "is_parent": True, "employment_income": 55_000},
        unit={"is_married": False},
    ),
    one(
        {**PARENT, "age": 30},
        {
            "age": 32,
            "is_parent": True,
            "self_employment_income": 16_000,
            "loss_relief": 4_000,
            "trading_loss": 0,
        },
        {"age": 4, "childcare_expenses": 3_000},
        unit={"is_married": True},
    ),
]
RESULTS = (
    PLA,
    ADG,
    "student_support_contribution",
    "student_support_dependants_income",
)


def results(sim):
    return np.array([get(sim, r) for r in RESULTS])


def computed():
    s = build(MIX)
    base = results(s)
    given = {k for us, h in MIX for ms, u in us for x in [*ms, u] for k in x} | {
        "region"
    }
    names = []
    for name, v in s.tax_benefit_system.variables.items():
        if (
            name in given
            or name in RESULTS
            or not v.formulas
            and not getattr(v, "adds", None)
        ):
            continue
        if str(v.definition_period).lower() != "year":
            continue
        pop = s.populations[v.entity.key]
        h = pop._holders.get(name)
        if h is not None and any(str(p) == "2026" for p in h.get_known_periods()):
            names.append(name)
    return s, base, sorted(names)


@pytest.mark.parametrize("part", range(4))
def test_c_every_computed_amount_entered_at_its_own_value(part):
    s, base, names = computed()
    out = []
    moved, broke = [], []
    started, done = time.time(), 0
    for name in names[part::4]:
        if time.time() - started > 600:
            break
        done += 1
        try:
            t = build(MIX)
            t.set_input(name, 2026, np.asarray(s.get_holder(name).get_array("2026")))
            d = np.abs(results(t) - base).max()
            if d > 0.02:
                moved.append(f"{name}:{d:.2f}")
        except Exception as e:
            broke.append(f"{name}:{type(e).__name__}")
    out.append(
        f"ENTER part {part} of {len(names)} names, {done} done of {len(names[part::4])}; base pla {f(base[0])} adg {f(base[1])} con {f(base[2])} inc {f(base[3])}"
    )
    out.append("  moved " + ", ".join(moved)[:380])
    out.append("  broke " + ", ".join(broke)[:380])
    show(out)


def test_d_years_nations_reforms_order():
    st = PARENT
    fam = lambda **h: one(st, {"employment_income": 12_746}, {"age": 3}, **h)
    fam2 = lambda **h: one(st, {"employment_income": 17_000}, {"age": 3}, **h)
    rich = lambda **h: one({**st, "savings_interest_income": 50_000}, {"age": 3}, **h)
    lim = one(st, {"employment_income": 18_957.98}, {"age": 3})
    out = []
    for y in (2022, 2023, 2024, 2025, 2026, 2027, 2029, 2030):
        try:
            s = build([fam(), fam2(), rich(), lim], y)
            out.append(f"YEAR {y} pla {f(get(s, PLA, y))} adg {f(get(s, ADG, y))}")
        except Exception as e:
            out.append(f"YEAR {y} {type(e).__name__} {str(e)[:150]}")
    s = build(
        [fam2(region=r) for r in ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")]
    )
    out.append("NATIONS " + f(get(s, PLA)))
    g = "gov.dfe."
    w = "2026-01-01.2027-12-31"
    for label, changes in {
        "threshold 30000": {g + "student_support_contribution.threshold": {w: 30_000}},
        "child ded 5000": {
            g + "student_support_contribution.child_deduction": {w: 5_000}
        },
        "max 100": {g + "student_support_contribution.maximum": {w: 100}},
        "adg rate 1": {g + "adult_dependants_grant.reduction_rate": {w: 1.0}},
        "pla threshold 0": {
            g + "parents_learning_allowance.reduction_threshold": {w: 0}
        },
        "PA 0": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {w: 0}},
    }.items():
        s = build(
            [
                fam(),
                fam2(),
                rich(),
                one(
                    st,
                    {
                        **SCHOOL,
                        "employment_income": 16_500,
                        "statutory_sick_pay": 1_000,
                    },
                ),
            ],
            reform=Reform.from_dict(changes, country_id="uk"),
        )
        out.append(f"REFORM {label} pla {f(get(s, PLA))} adg {f(get(s, ADG))}")
    old = {"age": 81, "private_pension_income": 45_000, "is_parent": True}
    big = [
        (
            [
                (
                    [
                        {**PARENT, "age": 50, "savings_interest_income": 3_000},
                        old,
                        {
                            **SCHOOL,
                            "employment_income": 13_000,
                            "statutory_sick_pay": 900,
                        },
                    ],
                    {},
                ),
                ([{"age": 82, "employment_income": 100}], {}),
            ],
            {},
        )
    ] + MIX
    later = [
        "household_net_income",
        "hbai_household_net_income",
        "universal_credit",
        "pension_credit",
        "housing_benefit",
        "income_tax",
        "winter_fuel_payment_charge",
        "gov_spending",
        "maintenance_loan",
    ]
    a = build(big)
    r1 = results(a)
    x1 = [get(a, v) for v in later]
    b = build(big)
    x2 = [get(b, v) for v in later]
    r2 = results(b)
    out.append(
        f"ORDER grants {np.abs(r1 - r2).max():.3f} rest {max(np.abs(p - q).max() for p, q in zip(x1, x2)):.3f}; grants {f(r1[0])} | {f(r1[1])}"
    )
    alone = np.array([results(build([h]))[:, 0] for h in big]).T
    out.append(f"ALONE v TOGETHER {np.abs(alone - r1).max():.3f}")
    show(out)
