"""Made-up households under a reform of the hours. Fails on purpose."""

from policyengine_core.reforms import Reform
from policyengine_uk.tests.test_probe_table import EX, NOUC, PARENT, TC, ctc, line, show


def test_j_reform_keys():
    out = []
    path = "gov.dfe.extended_childcare_entitlement.hours[1].amount"
    for key in (None, "2025", "2025-01-01.2025-12-31", "2025-04-01.2025-04-05", "2025-04-29.2025-04-30", "2025-04-06.2026-04-05"):
        r = Reform.from_dict({path: {key: 20}}, country_id="uk") if key else None
        out.append(line(str(key), 2025, [PARENT, dict(age=1, date_of_birth=20240406)], outputs=EX, reform=r))
    own = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT"}
    kids = [dict(age=2, date_of_birth=20220331), dict(age=0, date_of_birth=20240405)]
    # one paid week given for 2023; pay of 6,840 in 2024 with the weeks unsaid,
    # beside another family that gives 38 weeks
    fam = [ctc(employment_income=15000), dict(age=32, hours_worked=0, statutory_maternity_pay={2023: 180, 2024: 6840}, statutory_maternity_pay_weeks={2023: 1}), *kids]
    out.append(line("weeks given as -1", 2024, [fam[0], dict(fam[1], statutory_maternity_pay_weeks={2023: 1, 2024: -1}), *kids], NOUC, own, TC))
    for w, p in ((1, 0), (6, 0)):
        out.append(line(f"high {w}", 2024, [ctc(employment_income=15000), dict(age=32, hours_worked=0, statutory_maternity_pay=540.0 * w), *kids], NOUC, own, TC))
    for y, age, dob in ((2022, 2, 20200101), (2023, 3, 20200901), (2024, 3, 20210401)):
        for t, z in (("", {}), ("t0", dict(targeted_childcare_entitlement=0))):
            out.append(line(f"{y} b{dob}{t}", y, [PARENT, dict(age=age, date_of_birth=dob, **z)], outputs=EX))
    # both at once: a three year old and a one year old, zero given for both
    z = dict(targeted_childcare_entitlement=0)
    for y in (2025, 2026):
        for t, zz in (("", {}), ("t0", z)):
            out.append(line(f"two{y}{t}", y, [dict(PARENT, **zz), dict(age=2, date_of_birth=(y - 3) * 10000 + 1101, **zz), dict(age=3, date_of_birth=(y - 3) * 10000 + 901, **zz)], outputs=EX))
    show(out)
