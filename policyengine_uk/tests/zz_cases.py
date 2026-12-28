import json, sys

A = dict(is_claimant_or_partner=True)
own = lambda age=45, **k: dict(A, age=age, council_tax_reduction_liable_person=True, **k)
non = lambda age=26, **k: dict(A, age=age, council_tax_reduction_liable_person=False, **k)
work = dict(employment_income=30000, weekly_hours=37)
leaver = lambda **k: dict(dict(age=18, is_claimant_or_partner=False, council_tax_reduction_liable_person=False, is_before_child_benefit_terminal_date=True, current_education="NOT_IN_EDUCATION"), **k)
FREE, TEN, RES = [dict(council_tax_resident_interest=x) for x in ("FREEHOLDER", "STATUTORY_SECURE_OR_INTRODUCTORY_TENANT", "RESIDENT_ONLY")]
lodge = dict(pays_rent_to_householder=True, householder_rent_agreement_type="COMMERCIAL")
H, O = [dict(non_dependant_normally_resides_with=x) for x in ("HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS")]
R = dict(liable_for_share_of_household_rent=True)
M, OX, NE, ED, CA, LE = [("ENGLAND", "MERTON"), ("ENGLAND", "OXFORD"), ("ENGLAND", "NEWHAM"), ("SCOTLAND", "CITY_OF_EDINBURGH"), ("WALES", "CARDIFF"), ("ENGLAND", "LEEDS")]
stu = dict(council_tax_liability_disregard_category="STUDENTS_ETC", in_HE=True)
nd = dict(council_tax_liability_disregard_category="NOT_DISREGARDED")
u = lambda *m, **k: (m, k)
CASES = {
    "T leaver, two owners": (M, 1800, [u(own(47)), u(own(43), leaver())], [629.60, 900]),
    "T couple host, 1800": (M, 1800, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=38, **FREE)), u(dict(A, age=24, **work, **RES), **H)], [254.20, 600, 0]),
    "T couple host, 1800, no interests": (M, 1800, [u(own(48), own(46), is_married=True), u(own(38)), u(non(24, **work), **H)], [0, 600, 0]),
    "T couple alone": (M, 1800, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=24, **work, **RES))], [1108.40, 0]),
    "T couple alone, deduction entered": (M, 1800, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True, merton_council_tax_reduction_non_dep_deductions=345.80), u(dict(A, age=24, **work, **RES))], [1454.20, 0]),
    "T couple alone, Oxford": (OX, 1800, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=24, **work, **RES))], [1108.40, 0]),
    "T Oxford lodger pays only owner": (OX, 1800, [u(own(47)), u(non(26, employment_income=25220, weekly_hours=35, rent_paid_as_lodger=2600, householder_rent_agreement_type="COMMERCIAL"))], [1800, 0]),
    "T Oxford agreement only": (OX, 1800, [u(own(47)), u(own(43)), u(non(26, employment_income=25220, weekly_hours=35, **lodge))], [900, 208.40, 0]),
    "P1 Oxford boarder pays head": (OX, 1800, [u(own(47)), u(own(43)), u(non(26, employment_income=25220, weekly_hours=35, rent_paid_as_boarder=2600, householder_rent_agreement_type="COMMERCIAL"))], [900, 208.40, 0]),
    "P1 Oxford lodger pays head": (OX, 1800, [u(own(47)), u(own(43)), u(non(26, employment_income=25220, weekly_hours=35, rent_paid_as_lodger=2600, householder_rent_agreement_type="COMMERCIAL"))], [900, 208.40, 0]),
    "P1 Oxford boarder, joint tenants": (OX, 1800, [u(dict(A, age=47)), u(dict(A, age=43), **R), u(dict(A, age=26, employment_income=25220, weekly_hours=35, rent_paid_as_boarder=2600, householder_rent_agreement_type="COMMERCIAL"))], [900, 208.40, 0]),
    "Oxford boarder, one owner": (OX, 1800, [u(own(47)), u(non(26, employment_income=25220, weekly_hours=35, rent_paid_as_boarder=2600, householder_rent_agreement_type="COMMERCIAL"))], [1800, 0]),
    "P1b head+leaver, co-owner, adult with head": (M, 1800, [u(own(47), leaver()), u(own(43)), u(non(26), **H)], [629.60, 629.60, 0]),
    "P1b same in Oxford": (OX, 1800, [u(own(47), leaver()), u(own(43)), u(non(26), **H)], [629.60, 629.60, 0]),
    "RUN C": (M, 2520, [u(own(48)), u(own(45), leaver(), would_claim_council_tax_reduction=False), u(non(28, employment_income=15860, weekly_hours=16), **O)], [989.60, 0, 0]),
    "RUN C, both claim": (M, 2520, [u(own(48)), u(own(45), leaver()), u(non(28, employment_income=15860, weekly_hours=16), **O)], [989.60, 708.80, 0]),
    "P2 student removed, worker apart": (M, 1800, [u(dict(A, age=42, **TEN, **nd)), u(dict(A, age=35, **TEN, **stu), **R), u(dict(A, age=25, **work, **RES, **nd), **O)], [1800, 0, 0]),
    "P2 student removed, worker in unit": (M, 1800, [u(dict(A, age=42, **TEN, **nd)), u(dict(A, age=35, **TEN, **stu), dict(age=25, is_claimant_or_partner=False, **work, **RES, **nd), **R, **O)], [1800, 0]),
    "P2 owners, no rent flag": (M, 1800, [u(dict(A, age=42, **FREE, **nd)), u(dict(A, age=35, **FREE, **stu)), u(dict(A, age=25, **work, **RES, **nd), **O)], [1800, 0, 0]),
    "P2 worker lives with both": (M, 1800, [u(dict(A, age=42, **FREE, **nd)), u(dict(A, age=35, **FREE, **stu)), u(dict(A, age=25, **work, **RES, **nd))], [1108.40, 0, 0]),
    "P2 rent sharer 17 hosts worker": (M, 1800, [u(dict(A, age=42)), u(dict(A, age=17), **R), u(dict(A, age=25, **work), **O)], [1800, 0, 0]),
    "nobody else shares: OTHER means head": (M, 1800, [u(dict(A, age=42)), u(dict(A, age=25, **work), **O)], [1108.40, 0]),
    "RUN D couple of owners only hosts": (M, 2520, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=38, **FREE)), u(dict(A, age=24, employment_income=28600, weekly_hours=16, **RES), **H)], [494.20, 840, 0]),
    "RUN D in Oxford": (OX, 2520, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=38, **FREE)), u(dict(A, age=24, employment_income=28600, weekly_hours=16, **RES), **H)], [568.40, 840, 0]),
    "RUN D, liability entered, no interests": (M, 2520, [u(own(48), own(46), is_married=True), u(own(38)), u(non(24, employment_income=28600, weekly_hours=16), **H)], [148.40, 840, 0]),
    "RUN D, spouse has no interest": (M, 2520, [u(dict(A, age=48, **FREE), dict(A, age=46, **RES), is_married=True), u(dict(A, age=38, **FREE)), u(dict(A, age=24, employment_income=28600, weekly_hours=16, **RES), **H)], [148.40, 840, 0]),
    "couple of owners alone with a friend": (M, 2520, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE), is_married=True), u(dict(A, age=24, employment_income=28600, weekly_hours=16, **RES))], [1828.40, 0]),
    "P2b spouse by interests": (M, 1800, [u(dict(A, age=50, **FREE), dict(A, age=52, **RES), dict(age=25, is_claimant_or_partner=False, **work, **RES)), u(dict(A, age=42, **FREE))], [254.20, 254.20]),
    "leaver, three families": (M, 1800, [u(own(47)), u(own(43), leaver()), u(own(40))], [464.80, 600, 464.80]),
    "leaver in both": (M, 1800, [u(own(47), leaver()), u(own(43), leaver())], [629.60, 629.60]),
    "two leavers in one": (M, 1800, [u(own(47)), u(own(43), leaver(), leaver())], [359.20, 900]),
    "leaver with head family only": (M, 1800, [u(own(47), leaver(), **H), u(own(43))], [900, 900]),
    "leaver, Newham students": (NE, 1800, [u(own(47)), u(own(43, in_HE=True), leaver())], [237.92, 630]),
    "leaver, Child Benefit claimed": (M, 1800, [u(own(47)), u(own(43), leaver(), would_claim_child_benefit=True)], [900, 900]),
    "leaver aged 17": (M, 1800, [u(own(47)), u(own(43), leaver(age=17))], [900, 900]),
    "leaver, Edinburgh": (ED, 1800, [u(own(47)), u(own(43), leaver())], [611.40, 900]),
    "trainee, Edinburgh": (ED, 1800, [u(own(47)), u(own(43), leaver(is_in_approved_training=True))], [900, 900]),
    "trainee, Edinburgh pensioner head": (ED, 1800, [u(own(72)), u(own(43), leaver(is_in_approved_training=True))], [611.40, 900]),
    "leaver, Cardiff": (CA, 1800, [u(own(47)), u(own(43), leaver())], [551.60, 900]),
    "leaver, Leeds pensioners": (LE, 1800, [u(own(72)), u(own(71), leaver())], [629.60, 900]),
    "leaver, couple of owners": (M, 1800, [u(dict(A, age=48, **FREE), dict(A, age=46, **FREE)), u(dict(A, age=43, **FREE), {k: v for k, v in leaver(**RES).items() if k != "council_tax_reduction_liable_person"})], [464.80, 600]),
    "leaver, couple entered liable": (M, 1800, [u(own(48), own(46)), u(own(43), leaver())], [329.60, 600]),
    "leaver works for 30000": (M, 1800, [u(own(47)), u(own(43), leaver(**work))], [208.40, 900]),
    "leaver and brother of 25": (M, 1800, [u(own(47)), u(own(43), leaver(), dict(age=25, is_claimant_or_partner=False, council_tax_reduction_liable_person=False))], [494.40, 764.80]),
    "leaver and working friend": (M, 1800, [u(own(47)), u(own(43), leaver()), u(non(26, **work))], [283.80, 554.20, 0]),
    "leaver, sole family": (M, 1800, [u(own(47), leaver())], [1800]),
    "lodger pays head, couple of owners": (M, 1800, [u(dict(A, age=48, **FREE)), u(dict(A, age=46, **FREE), dict(A, age=45, **FREE)), u(dict(A, age=26, **work, **lodge, **RES))], [600, 254.20, 0]),
}


def main():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    out = {}
    for name, (area, bill, families, law) in CASES.items():
        d = lambda facts: {k: {2026: v} for k, v in facts.items() if k in system.variables}
        people, units = {}, {}
        for f, (members, extra) in enumerate(families):
            names = [f"p{f}{i}" for i in range(len(members))]
            for i, m in enumerate(members):
                people[names[i]] = d(dict(m, is_household_head=f == 0 and i == 0))
            units[f"u{f}"] = dict(members=names, **d(dict(dict(would_claim_uc=False, would_claim_child_benefit=False, would_claim_council_tax_reduction=True), **extra)))
        sim = Simulation(situation=dict(people=people, benunits=units, households=dict(h=dict(members=list(people), **d(dict(country=area[0], local_authority=area[1], council_tax=bill, savings=0))))))
        out[name] = [round(float(x), 2) for x in sim.calculate("simulated_council_tax_reduction_benunit", 2026)]
    json.dump(out, open(sys.argv[1], "w"))


if __name__ == "__main__":
    main()
