import pytest
from policyengine_uk.tests.test_fiscal_partition import traced_reads, reached_from


def test_path():
    c = traced_reads()
    v = "ni_pip_supplementary_payment"
    print("direct", sorted(c.get(v, ())))
    seen, q = {v: None}, [v]
    while q:
        x = q.pop(0)
        for y in sorted(c.get(x, ())):
            if y not in seen:
                seen[y] = x
                q.append(y)
    print("reaches", len(seen), sorted(seen)[:40])
    y, path = "pip", []
    while y and y in seen:
        path.append(y)
        y = seen[y]
    print("path to pip", path)
    pytest.fail("table")


def test_declared():
    assert "pip" in reached_from("ni_pip_supplementary_payment")
