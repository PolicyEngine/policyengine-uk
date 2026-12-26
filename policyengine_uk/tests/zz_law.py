"""Made-up homes: what each got before, gets here and gets by law. Throwaway."""
import datetime as dt
from fractions import Fraction

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation

Y = 2021
LAST = {}
D = dt.timedelta(days=1)
STARTS = [dt.date(2021 + (k + 3) // 12, (k + 3) % 12 + 1, 6) for k in range(13)]
PARTS = [(0, 1), (1, 5), (6, 1), (7, 5)]
PAYMENTS = [
    "universal_credit", "tax_free_childcare", "scottish_child_payment",
    "best_start_foods", "best_start_grant", "council_tax_benefit",
    "housing_benefit", "pension_credit", "esa_income", "income_support",
    "northern_ireland_energy_payment", "targeted_childcare_entitlement",
    "extended_childcare_entitlement", "wales_childcare_offer",
    "working_tax_credit", "child_tax_credit", "winter_fuel_allowance", "tv_licence",
]
SPECIAL = [
    "winter_fuel_allowance",
    "tax_free_childcare", "scottish_child_payment", "best_start_foods",
    "best_start_grant", "northern_ireland_energy_payment",
    "targeted_childcare_entitlement", "extended_childcare_entitlement",
]


def half_up(x):
    return int((x + Fraction(1, 2)) // 1)


def pence(pounds, months=12):
    whole = Fraction(round(float(pounds) * 100))
    return half_up(whole / months)


def by_law(maximum, earned, unearned, housing, allowed, rise):
    """(maximum, award) in pence for each of the four parts of the year. The
    first period has the rates of 2020-21, ``rise`` pounds a month lower."""
    out = []
    for part, (lower, higher, taper) in enumerate(
        [(29200, 51200, 63), (29300, 51500, 63), (29300, 51500, 63), (33500, 55700, 55)]
    ):
        most = pence(maximum - 520.02 - (12 * rise if part == 0 else 0)) + (8667 if part < 2 else 0)
        allowance = (lower if housing else higher) if allowed else 0
        over = max(pence(earned) - allowance, 0)
        taken = half_up(Fraction(over * taper, 100)) + pence(unearned)
        out.append((most, max(most - taken, 0)))
    return out


def scp_weeks(on):
    days = {k: (STARTS[k + 1] - STARTS[k]).days for k in range(12)}
    weeks, k = 0, 0
    while k < 12:
        if not on[k]:
            k += 1
            continue
        length = 0
        while k < 12 and on[k]:
            length += days[k]
            k += 1
        weeks += -(-length // 7)
    return min(weeks, 52)


def foods_share(own, gets, born):
    """The share of a child's year of Best Start Foods with an award in one of
    the two periods before (reg 10(2)); a week under one counts twice."""
    on = [a and g for a, g in zip(own, gets)]
    before = [on[0], on[0], *on]
    other = [g and not a for a, g in zip(own, gets)]
    earlier = [other[0], other[0], *other]
    paid = whole = 0
    for k in range(12):
        months = (STARTS[k].year - born.year) * 12 + STARTS[k].month - born.month
        weight = 0 if months < 0 or months >= 36 else (2 if months < 12 else 1)
        whole += weight
        paid += weight * (
            before[k] or before[k + 1] or other[k] or earlier[k] or earlier[k + 1])
    return paid / whole if whole else 0


def results(drawn):
    """The payments before, here and by law, one row for each home."""
    here = Simulation(situation=situation(drawn))
    unit = here.populations["benunit"]

    def of(name, sim=here):
        return np.asarray(sim.calculate(name, Y))

    earned = of("uc_earned_income_before_work_allowance")
    def total(name):
        return np.asarray(here.calculate(name, Y, map_to="benunit"), float)

    maximum = of("is_uc_eligible") * sum(
        total(f"uc_{e}") for e in ("standard_allowance", "child_element",
        "disability_elements", "carer_element", "housing_costs_element",
        "childcare_element")
    )
    unearned = of("uc_unearned_income")
    housing = of("uc_housing_costs_element") > 0
    allowed = of("is_uc_work_allowance_eligible")
    eligible = of("is_uc_eligible") & of("claims_universal_credit")
    members_of = unit.members_entity_id
    has = lambda name: np.bincount(members_of, of(name) > 0, minlength=len(eligible))
    kind = np.asarray(here.calculate("uc_standard_allowance_claimant_type", Y)).astype(str)
    old = {"SINGLE_YOUNG": 1.28, "SINGLE_OLD": 1.62, "COUPLE_YOUNG": 2.01, "COUPLE_OLD": 2.54}
    rise = (
        np.array([old[k] for k in kind]) + 1.25 * has("uc_individual_child_element")
        + 0.64 * has("uc_individual_disabled_child_element")
        + 2.12 * has("uc_individual_severely_disabled_child_element")
        + 1.71 * (of("uc_LCWRA_element") > 0)
        + 0.81 * np.rint(of("uc_carer_element") / 12 / 163.73)
        - 0.38 * np.rint(of("uc_non_dep_deductions") / 12 / 75.53) * housing
    )
    # Before: 63% and April's allowances all year, the year tested as a whole.
    allowance = 12.0 * allowed * np.where(housing, 293, 515)
    names = [n for _, units, _ in drawn for n in units]

    def with_inputs(**arrays):
        extra = {
            n: {v: a[i].item() for v, a in arrays.items()} for i, n in enumerate(names)
        }
        return Simulation(situation=situation(drawn, extra=extra))

    # An entered reduction gives the year's own maximum amount, as on main.
    main_maximum = np.asarray(
        with_inputs(uc_income_reduction=np.zeros(len(names)))
        .calculate("uc_maximum_amount", Y)
    )
    reduction = np.minimum(
        main_maximum, np.float32(0.63) * np.maximum(0, earned - allowance) + unearned
    )
    before = with_inputs(uc_income_reduction=reduction)
    awards = [
        by_law(*x) if e else [(0, 0)] * 4
        for x, e in zip(zip(maximum, earned, unearned, housing, allowed, rise), eligible)
    ]
    top_up = np.asarray(
        here.calculate("tax_free_childcare_without_universal_credit", Y)
    )
    member_of = unit.members_entity_id
    T = np.bincount(member_of, top_up, minlength=len(names))
    person = here.populations["person"]
    age, since = of("age"), of("months_since_last_birthday")
    scotland = np.asarray(here.calculate("country", Y)) == "SCOTLAND"
    home_of_unit = np.zeros(len(names), int)
    home_of_unit[member_of] = here.populations["household"].members_entity_id
    young = np.bincount(
        member_of, (age < 6) & of("would_claim_scp") & of("is_scp_eligible_child"),
        minlength=len(names),
    ) * scotland[home_of_unit]
    legacy = sum(
        np.bincount(member_of, of(v), minlength=len(names))
        for v in ("child_tax_credit_reported", "working_tax_credit_reported",
                  "housing_benefit_reported")
    ) > 0
    chosen = []
    for i, parts in enumerate(awards):
        have = [k for k in range(4) if parts[k][1] > 0]
        options = [have]
        if T[i] > 0 and not legacy[i]:
            options = [have] + [
                q for q in ([k for k in have if k < 2], [k for k in have if k > 1])
                if q and q != have
            ] + [[]]
        def worth(s):
            on = [any(PARTS[k][0] <= m < sum(PARTS[k]) for k in s) for m in range(12)]
            quarters = sum(not any(on[q:q + 3]) for q in (0, 3, 6, 9))
            return (
                sum(parts[k][1] / 100 * PARTS[k][1] for k in s)
                + 10 * young[i] * scp_weeks(on) + T[i] * quarters / 4
            ), quarters, on
        best = max(options, key=lambda s: worth(s)[0])
        chosen.append((best, *worth(best)))
    states = []
    for k in range(4):
        states.append(with_inputs(
            uc_maximum_amount=np.array([a[k][0] * 0.12 for a in awards]),
            uc_income_reduction=np.array([(a[k][0] - a[k][1]) * 0.12 for a in awards]),
            forgoes_universal_credit_for_tax_free_childcare=np.array(
                [a[k][1] > 0 and k not in c[0] for a, c in zip(awards, chosen)]
            ),
        ))

    LAST.update(states=states, here=here)

    def table(sim):
        return {
            v: np.asarray(sim.calculate(v, Y, map_to="household"), float)
            for v in [*PAYMENTS, "household_net_income"]
        }

    b, h, s = table(before), table(here), [table(x) for x in states]
    law = {v: sum(n * t[v] for (_, n), t in zip(PARTS, s)) / 12 for v in b}
    homes_n = len(drawn)

    def home_sum(values):
        return np.bincount(home_of_unit, values, minlength=homes_n)

    # Tax-Free Childcare by the quarter.
    some = [np.asarray(x.calculate("tax_free_childcare", Y)) for x in states]
    tfc_most = np.bincount(member_of, np.maximum.reduce(some), minlength=len(names))
    law["tax_free_childcare"] = home_sum(
        np.array([m * c[2] / 4 for m, c in zip(tfc_most, chosen)])
    )
    # Payments a family gets by its own weeks, days or terms.
    def unit_values(name, how=np.maximum):
        per = [np.asarray(x.calculate(name, Y)) for x in states]
        if len(per[0]) != len(names):
            per = [np.bincount(member_of, p, minlength=len(names)) for p in per]
        return per
    scp = unit_values("scottish_child_payment")
    foods = unit_values("best_start_foods")
    grant = unit_values("best_start_grant")
    energy = unit_values("northern_ireland_energy_payment")
    ons = [c[3] for c in chosen]
    full = [all(p[i] > 0 for p in scp) for i in range(len(names))]
    law["scottish_child_payment"] = home_sum(np.array([
        max(p[i] for p in scp) * (1 if full[i] else scp_weeks(
            [scp[k][i] > 0 for k, (_, n) in enumerate(PARTS) for _ in range(n)]) / 52)
        for i in range(len(names))
    ]))
    each = [np.asarray(x.calculate("best_start_foods", Y), float) for x in states]
    law["best_start_foods"] = np.zeros(homes_n)
    for j in np.flatnonzero(np.maximum.reduce(each) > 0):
        least, most = min(e[j] for e in each), max(e[j] for e in each)
        first_of = 2021 * 12 + 9 - int(age[j]) * 12 - int(round(float(since[j])))
        born = dt.date(first_of // 12, first_of % 12 + 1, 6)
        i = member_of[j]
        law["best_start_foods"][home_of_unit[i]] += least + (most - least) * foods_share(
            ons[i], [e[j] > least for e, (_, n) in zip(each, PARTS) for _ in range(n)], born)
    law["northern_ireland_energy_payment"] = home_sum(energy[3])
    # The qualifying week, 20 to 26 September, is in the second of the four parts.
    law["winter_fuel_allowance"] = s[1]["winter_fuel_allowance"]
    law["best_start_grant"] = home_sum(np.array([
        max(p[i] for p in grant) for i in range(len(names))
    ]))
    # Housing Benefit, Pension Credit or Income Support in each period.
    others = [sum(np.asarray(x.calculate(v, Y)) for v in
              ("housing_benefit", "pension_credit", "income_support", "claimant_or_partner_esa_income")) for x in states]
    rest = [[others[k][i] > 0 for k, (_, n) in enumerate(PARTS) for _ in range(n)]
            for i in range(len(names))]
    for i in range(len(names)):  # A birth, or a second birthday, away from an award.
        if max(p[i] for p in grant) == min(p[i] for p in grant):
            continue
        for j in np.flatnonzero(member_of == i):
            a = age[j]
            back = int(a) * 12 + int(round(float(since[j])))
            first_of = 2021 * 12 + 9 - back
            born = dt.date(first_of // 12, first_of % 12 + 1, 6)
            two = born.replace(year=born.year + 2)
            for test, amount, first, last in (
                (born >= STARTS[0], None, born - 112 * D, born + 183 * D),
                (STARTS[0] <= two < STARTS[12], 252.5, two, two + 548 * D),
            ):
                on = ons[i]
                near = any(
                    on[k] and STARTS[k] <= last
                    and first < (STARTS + [STARTS[12] + 30 * D])[k + 2] for k in range(12)
                ) or any(
                    x and STARTS[k] <= last and first < STARTS[k + 1]
                    for k, x in enumerate(rest[i])
                )
                if test and not near:
                    lost = amount or max(
                        np.asarray(x.calculate("best_start_pregnancy_and_baby_payment", Y))[i]
                        for x in states
                    )
                    law["best_start_grant"][home_of_unit[i]] -= lost
    # Places in England by the term.
    from policyengine_uk.utils.childcare import targeted_childcare_terms
    for name, keeps in (("targeted_childcare_entitlement", True),
                        ("extended_childcare_entitlement", False)):
        per = [np.asarray(x.calculate(name, Y, map_to="household"), float) for x in states]
        at = [per[1], per[1], per[3]]
        if not keeps:
            law[name] = sum(at) / 3
            continue
        child = [np.asarray(x.calculate(name, Y)) for x in states]
        terms = np.array(targeted_childcare_terms(person, here.default_period_ if hasattr(here, "default_period_") else __import__("policyengine_core").periods.period(Y), here.tax_benefit_system.parameters)).astype(int)
        total = np.zeros(homes_n)
        house = here.populations["household"].members_entity_id
        for j in np.flatnonzero(np.maximum.reduce(child) > 0):
            most, held, got = max(c[j] for c in child), False, 0
            for t, k in enumerate((1, 1, 3)):
                if terms[t][j] and (child[k][j] > 0 or held):
                    held, got = True, got + 1
            total[house[j]] += most * got / max(terms[:, j].sum(), 1)
        law[name] = total
    law["household_net_income"] = law["household_net_income"] + sum(
        law[v] - sum(n * t[v] for (_, n), t in zip(PARTS, s)) / 12 for v in SPECIAL
    )
    # Oxford's bands of 2021-22 aren't in the model, so a home with a working-age
    # claim there has to stay as on main.
    oxford = np.array([x[2].get("local_authority") == "OXFORD" for x in drawn])
    kept = oxford & (home_sum(of("uc_counts_the_whole_year").astype(float)) > 0)
    for v in law:
        law[v] = np.where(kept, b[v], law[v])
    LAST.update(oxford=oxford, kept=kept)
    return b, h, law, awards, chosen, home_of_unit
