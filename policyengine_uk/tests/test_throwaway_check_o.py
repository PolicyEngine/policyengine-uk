import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "lists", Path(__file__).parent / "code_health" / "test_hbai_income_lists.py"
)
lists = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lists)
TESTS = [getattr(lists, n) for n in dir(lists) if n.startswith("test_")]


def failures():
    failed = []
    for test in TESTS:
        try:
            test()
        except AssertionError:
            failed.append(test.__name__)
    return failed


@pytest.mark.parametrize(
    "where",
    [
        ["HBAI_INCOME"],
        ["HBAI_BENEFITS"],
        ["HOUSEHOLD_BENEFITS"],
        ["HBAI_INCOME", "HBAI_BENEFITS"],
        ["HBAI_INCOME", "HOUSEHOLD_BENEFITS"],
        ["HBAI_BENEFITS", "HOUSEHOLD_BENEFITS"],
    ],
)
def test_a_payment_missing_from_any_list_fails(monkeypatch, where):
    assert len(TESTS) == 4 and not failures()
    for name in where:
        monkeypatch.setattr(lists, name, getattr(lists, name) | {"new_cash"})
    print(where, failures())
    assert failures()


def test_dropping_a_payment_fails(monkeypatch):
    everything = lists.HBAI_INCOME | lists.HBAI_BENEFITS | lists.HOUSEHOLD_BENEFITS
    quiet = []
    for payment in sorted(everything):
        for name in ("HBAI_INCOME", "HBAI_BENEFITS", "HOUSEHOLD_BENEFITS"):
            whole = getattr(lists, name)
            if payment in whole:
                setattr(lists, name, whole - {payment})
                others = [
                    n
                    for n in ("HBAI_INCOME", "HBAI_BENEFITS", "HOUSEHOLD_BENEFITS")
                    if payment in getattr(lists, n)
                ]
                if not failures() and others:
                    quiet.append((payment, name))
                setattr(lists, name, whole)
    assert not quiet
