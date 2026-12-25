"""Made-up families only: fails on purpose to print its table. Not for merging."""
import pytest

from policyengine_uk.tests.couple_probe_lib import simulate

Y = 2024
C, W = "child_tax_credit_reported", "working_tax_credit_reported"
S = {"current_education": "UPPER_SECONDARY"}


def unit(people, **entry):
    return people, entry


def situation(*units):
    people, benunits, households = {}, {}, {}
    for i, (members, entry) in enumerate(units):
        names = [f"p{i}{j}" for j in range(len(members))]
        for name, values in zip(names, members):
            people[name] = {k: {Y: v} for k, v in values.items()}
        benunits[f"b{i}"] = {
            "members": names,
            "would_claim_uc": {Y: False},
            **{k: {Y: v} for k, v in entry.items()},
        }
        households[f"h{i}"] = {"members": names}
    return {"people": people, "benunits": benunits, "households": households}


def p(age, **k):
    return {"age": age, **k}


PARENT_GROWN = [p(50, weekly_hours=30), p(25, weekly_hours=30, **{W: 3000})]
WIDE = [p(50, weekly_hours=30), p(29, **{C: 3000, W: 3000}), p(5)]
STEP = [p(50), p(28, **{C: 3000}), p(29), p(5)]
YOUNG = [p(19), p(17, **{C: 3000}), p(1)]
YOUNGS = [p(19), p(17, **{C: 3000}, **S), p(1)]
YOUNGF = [p(19, is_parent=True), p(17, is_parent=True, **{C: 3000}), p(1)]
MID = [p(36), p(19, **{C: 3000}), p(1)]
FLAG19 = [p(40, is_parent=True), p(19, **{C: 3000}, **S), p(5)]
SCH = [p(45), p(18, **{C: 3000}, **S), p(1)]
SCHE = [p(45, **{C: 3000}), p(18, **S), p(1)]
R = "is_claimant_or_partner"


def roles(people, given):
    return [dict(x, **({} if g is None else {R: g})) for x, g in zip(people, given)]


N = {"current_education": "NOT_IN_EDUCATION"}
YOUNGN = [p(19, weekly_hours=30), p(17, **{C: 3000}, **N), p(1)]
OLDN = [p(40, weekly_hours=30), p(17, **{C: 3000, W: 3000}, **N), p(1)]
CASES = {
    "14 19+17 out of school+1, none": [unit(YOUNGN)],
    "14 19+17 out of school+1, married": [unit(YOUNGN, is_married=True)],
    "14 19+17 out of school+1, couple": [unit(YOUNGN, is_couple=True)],
    "14 19+17 out of school+1, roles": [unit(roles(YOUNGN, [True, True, False]))],
    "14 40+17 out of school+1, couple": [unit(OLDN, is_couple=True)],
    "14 40+17 out of school+1, roles": [unit(roles(OLDN, [True, True, False]))],
    "15 lone 45+17 school own WTC+10, married True": [unit([p(45, **{C: 3000}), p(17, **{W: 3000}, **S), p(10)], is_married=True)],
    "15 lone 45+18 school own WTC+10, married True": [unit([p(45, **{C: 3000}), p(18, **{W: 3000}, **S), p(10)], is_married=True)],
    "15 lone 45+18 school own WTC+10, married False": [unit([p(45, **{C: 3000}), p(18, **{W: 3000}, **S), p(10)], is_married=False)],
    "16 two single 50+28 (friends), COUPLE False": [unit([p(50, weekly_hours=30), p(28, **{W: 3000})], is_couple=False)],
    "17 50 flagged+29+5, married False": [unit([p(50, is_parent=True), WIDE[1], p(5)], is_married=False)],
    "17 50 flagged+29 flagged+5, married False": [unit([p(50, is_parent=True), dict(WIDE[1], is_parent=True), p(5)], is_married=False)],
    "1 grown child 25, no entry": [unit(PARENT_GROWN)],
    "1 grown child 25, married False": [unit(PARENT_GROWN, is_married=False)],
    "1 grown child 25, married True": [unit(PARENT_GROWN, is_married=True)],
    "1 grown child 25, SINGLE": [unit(PARENT_GROWN, relation_type="SINGLE")],
    "2 50+29+5, no entry": [unit(WIDE)],
    "2 50+29+5, SINGLE": [unit(WIDE, relation_type="SINGLE")],
    "2 50+29+5, married": [unit(WIDE, is_married=True)],
    "2 50+29+5, COUPLE, younger flagged": [unit([WIDE[0], dict(WIDE[1], is_parent=True), WIDE[2]])],
    "3 roles T F F + married": [unit(roles(WIDE, [True, False, False]), is_married=True)],
    "3 roles T F F": [unit(roles(WIDE, [True, False, False]))],
    "3 roles T T F": [unit(roles(WIDE, [True, True, False]))],
    "3 role on younger only": [unit(roles(WIDE, [None, True, None]))],
    "3 role on younger only, elder reports": [unit(roles([dict(WIDE[0], **{C: 3000}), p(29), p(5)], [None, True, None]))],
    "3 roles all F": [unit(roles(WIDE, [False] * 3))],
    "3 roles all F + married": [unit(roles(WIDE, [False] * 3), is_married=True)],
    "4 50, wife 28, son 29, 5; married": [unit(STEP, is_married=True)],
    "4 50, wife 28, son 29, 5; none": [unit(STEP)],
    "4 50, wife 29, son 25 own WTC; married": [unit([p(50), p(29, **{C: 3000}), p(25, weekly_hours=30, **{W: 3000}), p(5)], is_married=True)],
    "5 19+17+1, none": [unit(YOUNG)],
    "5 19+17+1, married": [unit(YOUNG, is_married=True)],
    "5 19+17+1, couple": [unit(YOUNG, is_couple=True)],
    "5 19+17+1, COUPLE": [unit(YOUNG, relation_type="COUPLE")],
    "5 19+17 in school+1, couple": [unit(YOUNGS, is_couple=True)],
    "5 19+17+1, both flagged": [unit(YOUNGF)],
    "6 40 flagged+19 in school+5, married": [unit(FLAG19, is_married=True)],
    "6 45+18 in school+1, married": [unit(SCH, is_married=True)],
    "6 same, report on elder": [unit(SCHE, is_married=True)],
    "6 45+18 in school+1, roles": [unit(roles(SCH, [True, True, False]))],
    "7 36+19+1, none": [unit(MID)],
    "7 36+19+1, married": [unit(MID, is_married=True)],
    "8 lone 30, own WTC": [unit([p(30, weekly_hours=30, **{W: 3000})])],
    "8 lone 30, married True": [unit([p(30, weekly_hours=30, **{W: 3000})], is_married=True)],
    "8 15 alone with CTC, married": [unit([p(15, **{C: 3000}), p(1)], is_married=True)],
    "8 17 lone parent": [unit([p(17, **{C: 3000}, **S), p(1)])],
    "9 A married 50+29, B 50+25 grown": [unit(WIDE, is_married=True), unit(PARENT_GROWN)],
    "9 A 50+29 none, B married 40+38": [unit(WIDE), unit([p(40, **{C: 3000}), p(38), p(5)], is_married=True)],
    "9 A couple entry, B 40+38 none": [unit(WIDE, is_couple=True), unit([p(40), p(38, **{C: 3000}), p(5)])],
    "9 A roles, B 40+38 none": [unit(roles(WIDE, [True, True, False])), unit([p(40), p(38, **{C: 3000}), p(5)])],
    "10 married 50+29, 18 own WTC, 10": [unit([p(50), p(29, **{C: 3000}), p(18, **{W: 3000}, **S), p(10)], is_married=True)],
    "11 70 head, flagged 45+43, 5": [unit([p(70), p(45, is_parent=True, **{C: 3000}), p(43, is_parent=True), p(5)], is_married=True)],
    "12 BODY 50 (30 h)+29, no child, none": [unit([p(50, weekly_hours=30), p(29, **{W: 3000})])],
    "12 BODY 50 (30 h)+29, no child, married": [unit([p(50, weekly_hours=30), p(29, **{W: 3000})], is_married=True)],
    "13 married 50+29, younger earns 30k": [unit([p(50, weekly_hours=30), p(29, employment_income=30000, weekly_hours=30, **{C: 3000}), p(5)], is_married=True)],
}
PRINTED = ("1 grown child 25, married F", "2 50+29+5, SINGLE", "3 roles T F F", "3 roles all F", "5 19+17+1, COUPLE", "7 36+19+1, married", "8 lone", "9 A roles", "12 BODY 50 (30 h)+29, no child, married", "10 ", "13 ", "5 19+17 in", "5 19+17+1, none", "8 17", "3 roles T T F", "2 50+29+5, married", "1 grown child 25, married T", "9 A married", "6 45+18 in school+1, married", "6 same", "4 50, wife 29, son 25")
KEYS = [k for k in CASES if not k.startswith(PRINTED) or k == "3 roles T F F + married"]


@pytest.mark.parametrize("part", range(2))
def test_cases(part):
    rows = []
    for key in KEYS[part::2]:
        cells = []
        for version in ("main", "before", "now", "alt", "alt2"):
            s = simulate(situation(*CASES[key]), version)
            tc = [f"{c:.0f}+{w:.0f}" for c, w in zip(s.calculate("child_tax_credit", Y), s.calculate("working_tax_credit", Y))]
            cells.append("/".join(tc))
            if version == "now":
                note = "own" + "".join(str(int(x)) for x in s.calculate("receives_tax_credits_in_own_right", Y))
                note += " ch" + "".join(str(int(x)) for x in s.calculate("is_child_or_qualifying_young_person_for_child_tax_credit", Y))
                note += " cp" + "".join(str(int(x)) for x in s.calculate(R, Y))
                note += " aw" + ",".join(f"{x:.0f}" for x in s.calculate("tax_credit_award", Y))
        rows.append(f"{key} | {' | '.join(cells)} | {note}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
