"""Made-up homes for the Carer Additional Person Payment, with a week-by-week
history each, and the payment by hand (SSI 2023/302 regs 14B, 16(1), (1B), (2)).
Uses nothing of the model. 2027 on: the rates are the model's own projections."""
import random

RATES = {2024: (81.90, 0), 2025: (83.30, 0), 2026: (86.45, 10.40), 2027: None, 2028: None, 2029: None, 2030: None}
COUNTS = {2025: 30, 2026: 300, 2027: 60, 2028: 40, 2029: 30, 2030: 60}
KINDS = (["full"] * 4 + ["pension"] * 3 + ["later_pension", "war_all_year", "war_all_year", "war_part", "war_part", "war_part",
         "war_and_pension", "war_part_and_pension", "esa", "jsa", "maternity", "award_part", "award_part_war", "award_part_esa",
         "mover", "mover_pension", "mover_war", "late_care", "late_care_entered", "elsewhere", "elsewhere", "no_care"])


def homes(year, rate):
    r = random.Random(36060 + year)
    out = []
    for i in range(COUNTS[year]):
        kind = KINDS[i % len(KINDS)]
        nation = "SCOTLAND"
        if kind in ("mover", "mover_pension", "mover_war", "elsewhere"):
            nation = ["ENGLAND", "WALES", "NORTHERN_IRELAND"][r.randrange(3)]
        old = "pension" in kind
        me = {"age": 72 if old else r.choice([25, 34, 48, 60]), "care_hours": 40, "count": r.choice([1, 1, 1, 2, 3])}
        award, care = [1] * 52, [1] * 52
        lap = [0.0] * 52
        def add(name, weekly, first, last):
            for w in range(first, last):
                lap[w] += weekly
            me[name] = round(me.get(name, 0) + weekly * (last - first), 2)
        war = r.choice([20, 45.07, 60, 80, rate, rate - 0.01, 110, 188.15])
        first = r.randrange(1, 52)
        ends = r.random() < 0.5
        if kind in ("pension", "mover_pension"):
            add("state_pension", r.choice([10, 30, 50, 70, 85, rate - 0.01, rate, 120, 241.30]), 0, 52)
        if kind == "later_pension":
            add("state_pension", r.choice([60, 100, 150, 216.46, 241.30]), first, 52)
        if kind in ("war_all_year", "mover_war", "award_part_war"):
            add("war_widows_pension", war, 0, 52); me["war_widows_pension_weeks"] = 52
        if kind in ("war_part", "war_part_and_pension"):
            a, b = (0, first) if ends else (first, 52)
            add("war_widows_pension", war, a, b); me["war_widows_pension_weeks"] = b - a
        if kind == "war_part_and_pension":
            add("state_pension", r.choice([10, 30, 50]), 0, 52)
        if kind == "war_and_pension":
            add("state_pension", r.choice([10, 30, 50]), 0, 52)
            add("war_widows_pension", war / 2, 0, 52); me["war_widows_pension_weeks"] = 52
        if kind == "esa":
            add("esa_contrib", 95.55, 0, r.randrange(1, 48))
        if kind == "jsa":
            add("jsa_contrib", 95.55, 0, r.randrange(1, 27))
        if kind == "maternity":
            add("maternity_allowance", r.choice([80, 100, 194.32]), 0, r.randrange(1, 40))
        if kind.startswith("award_part"):
            n = r.randrange(2, 50)
            award = [0] * (52 - n) + [1] * n
            me["carer_support_payment_pre_overlap"] = round(n * rate, 2)
            if kind == "award_part_esa":
                add("esa_contrib", 95.55, 52 - r.randrange(1, n), 52)
        if kind.startswith("mover"):
            n = r.randrange(1, 14)
            award = [1] * n + [0] * (52 - n)
        if kind.startswith("late_care"):
            care = [0] * first + [1] * (52 - first)
            if kind.endswith("entered"):
                me["carer_additional_person_weeks"] = 52 - first
        if kind == "elsewhere":
            award = [0] * 52
        if kind == "no_care":
            award = [0] * 52; me["care_hours"] = 0
        left = [max(round(rate - x, 2), 0) * a for x, a in zip(lap, award)]
        if kind.startswith("mover") or kind == "award_part_esa":
            me["carer_support_payment"] = round(sum(left), 2)
        weeks = sum(1 for x, c in zip(left, care) if x > 0 and c)
        young = me["age"] < 66
        out.append({"kind": kind, "nation": nation, "me": me, "weeks": weeks, "left": round(sum(left), 2),
                    "partner": r.random() < 0.35, "kids": r.choice([0, 0, 1, 2]) if young else 0,
                    "rent": r.choice([0, 0, 5200]), "uc": young and r.random() < 0.5,
                    "own": round(r.choice([0, 0, 0, 4000, 9000]), 2) if not young else 0,
                    "lodger": r.random() < 0.15,
                    "oxford": nation == "ENGLAND" and r.random() < 0.7})
    return out
