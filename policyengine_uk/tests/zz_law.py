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
PARTS = [(0, 6), (6, 1), (7, 5)]
PAYMENTS = [
    "universal_credit", "tax_free_childcare", "scottish_child_payment",
    "best_start_foods", "best_start_grant", "council_tax_benefit",
    "housing_benefit", "pension_credit", "esa_income", "income_support",
    "northern_ireland_energy_payment", "targeted_childcare_entitlement",
    "extended_childcare_entitlement", "wales_childcare_offer",
]
SPECIAL = [
    "tax_free_childcare", "scottish_child_payment", "best_start_foods",
    "best_start_grant", "northern_ireland_energy_payment",
    "targeted_childcare_entitlement", "extended_childcare_entitlement",
]


def half_up(x):
    return int((x + Fraction(1, 2)) // 1)


def pence(pounds, months=12):
    whole = Fraction(round(float(pounds) * 100))
    return half_up(whole / months)


def by_law(maximum, earned, unearned, housing, allowed):
    """(maximum, award) in pence for each of the three parts of the year."""
    out = []
    for part, (lower, higher, taper) in enumerate(
        [(29300, 51500, 63), (29300, 51500, 63), (33500, 55700, 55)]
    ):
        most = pence(maximum - 520.02) + (8667 if part == 0 else 0)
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


def foods_days(on):
    """Days in the year on Best Start Foods: from the end of the first whole
    period (all along if in the first) to eight weeks after the last one."""
    paid = set()
    for k in range(12):
        if on[k]:
            first = STARTS[k + 1] if k and not on[k - 1] else STARTS[k]
            last = STARTS[k + 1] + 55 * D
            day = first
            while day <= last:
                if day < STARTS[12]:
                    paid.add(day)
                day += D
    return len(paid)


def results(drawn):
    """The payments before, here and by law, one row for each home."""
    here = Simulation(situation=situation(drawn))
    unit = here.populations["benunit"]

    def of(name, sim=here):
        return np.asarray(sim.calculate(name, Y))

    earned = of("uc_earned_income_before_work_allowance")
    maximum = of("uc_maximum_amount")
    unearned = of("uc_unearned_income")
    housing = of("uc_housing_costs_element") > 0
    allowed = of("is_uc_work_allowance_eligible")
    eligible = of("is_uc_eligible") & of("claims_universal_credit")
    # Before: 63% and April's allowances all year, the year tested as a whole.
    allowance = 12.0 * allowed * np.where(housing, 293, 515)
    reduction = np.minimum(
        maximum, np.float32(0.63) * np.maximum(0, earned - allowance) + unearned
    )
    names = [n for _, units, _ in drawn for n in units]

    def with_inputs(**arrays):
        extra = {
            n: {v: a[i].item() for v, a in arrays.items()} for i, n in enumerate(names)
        }
        return Simulation(situation=situation(drawn, extra=extra))

    before = with_inputs(uc_income_reduction=reduction)
    awards = [
        by_law(*x) if e else [(0, 0)] * 3
        for x, e in zip(zip(maximum, earned, unearned, housing, allowed), eligible)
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
        have = [k for k in range(3) if parts[k][1] > 0]
        options = [have]
        if T[i] > 0 and not legacy[i]:
            options = [have] + [[k] for k in have if len(have) > 1] + [[]]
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
    for k in range(3):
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
        max(p[i] for p in scp) * (1 if full[i] else scp_weeks(ons[i]) / 52)
        for i in range(len(names))
    ]))
    law["best_start_foods"] = home_sum(np.array([
        min(p[i] for p in foods)
        + (max(p[i] for p in foods) - min(p[i] for p in foods))
        * foods_days(ons[i]) / 365
        for i in range(len(names))
    ]))
    law["northern_ireland_energy_payment"] = home_sum(energy[2])
    law["best_start_grant"] = home_sum(np.array([
        max(p[i] for p in grant) for i in range(len(names))
    ]))
    children = [k for a, _, _ in drawn for k in a]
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
        at = [per[0], per[0], per[2]]
        if not keeps:
            law[name] = sum(at) / 3
            continue
        child = [np.asarray(x.calculate(name, Y)) for x in states]
        terms = np.array(targeted_childcare_terms(person, here.default_period_ if hasattr(here, "default_period_") else __import__("policyengine_core").periods.period(Y), here.tax_benefit_system.parameters)).astype(int)
        total = np.zeros(homes_n)
        house = here.populations["household"].members_entity_id
        for j in np.flatnonzero(np.maximum.reduce(child) > 0):
            most, held, got = max(c[j] for c in child), False, 0
            for t, k in enumerate((0, 0, 2)):
                if terms[t][j] and (child[k][j] > 0 or held):
                    held, got = True, got + 1
            total[house[j]] += most * got / max(terms[:, j].sum(), 1)
        law[name] = total
    law["household_net_income"] = law["household_net_income"] + sum(
        law[v] - sum(n * t[v] for (_, n), t in zip(PARTS, s)) / 12 for v in SPECIAL
    )
    return b, h, law, awards, chosen, home_of_unit
