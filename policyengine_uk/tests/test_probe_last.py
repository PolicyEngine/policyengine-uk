"""Made-up households: the leave status set directly. Fails on purpose."""

from policyengine_uk.tests.test_probe_table import E6, line, show


def test_l_direct():
    own = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0}
    nouc = dict(would_claim_uc=False)
    p = dict(age=34, is_parent=True)
    out = []
    for v in (True, False):
        out.append(line(f"ssp direct {v}", 2026, [dict(p, employment_income=4500, statutory_sick_pay=500, extended_childcare_entitlement_on_specified_leave=v), dict(age=4, date_of_birth=20220210)], nouc, own, E6))
        out.append(line(f"unpaid direct {v}", 2023, [dict(p, tax_free_childcare_qualifying_temporary_absence=True, extended_childcare_entitlement_on_specified_leave=v), dict(age=4, date_of_birth=20190210), dict(age=1, date_of_birth=20220610)], nouc, own, E6))
        out.append(line(f"unpaid only {v}", 2023, [dict(p, extended_childcare_entitlement_on_specified_leave=v), dict(age=4, date_of_birth=20190210), dict(age=1, date_of_birth=20220610)], nouc, own, E6))
    show(out)
