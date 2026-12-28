PLAN = [(f"deep:{r}:{x}", ("change", "new", "cured")) for r in ("cut", "rate") for x in ("gov_balance", "income_decile", "tv_licence", "in_poverty_ahc", "pension_credit_earnings_disregard", "gift_aid_charge", "uses_property_allowance", "makes_marriage_allowance_election")]
import time
import pytest
import zz_versions


def test_cost():
    t0, lines = time.time(), []
    for kind, versions in PLAN:
        for v in versions:
            if time.time() - t0 > 960: lines.append(f"COST|{v}|{kind}|no time left"); continue
            lines.append(f"COST|{v}|{kind}|{zz_versions.run(v, 'zz_cost.py', kind)[-400:]}")
    pytest.fail("\n".join(lines), pytrace=False)
