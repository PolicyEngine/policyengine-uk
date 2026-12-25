from policyengine_uk.tests.test_council_tax_reduction_pensioner_unlisted_carers import *


def test_orders():
    out = []
    pip = {"pip_dl_category": "STANDARD", "age": 40, **ALLOWANCE}
    a, b = {**DISABLED, "age": 80, CARER_STOPPED: True}, {**DISABLED, "age": 78}
    for couple in ([a, b], [b, a]):
        out.append(["%.2f" % x for x in premium_and_reduction("ENGLAND", 2026, 14000, couple, [pip])])
    raise AssertionError(f"@@ patient first, then second: {out}")
