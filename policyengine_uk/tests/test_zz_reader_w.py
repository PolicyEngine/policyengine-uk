"""Throwaway table for a review: not for merging."""
import pytest

from policyengine_uk.tests.test_zz_reader_v import PAY_NAME as PAY, build


def bills(homes, v=PAY, year=2025):
    return [round(float(x), 2) for x in build(year, homes).calculate(v, year)]


def fam(ages, pays, bill=2400, claim=True, ben=None, person=None, **k):
    f = [dict(age=a, employment_income=float(p)) for a, p in zip(ages, list(pays) + [0] * 9)]
    for i, more in (person or {}).items():
        f[i].update(more)
    return dict(bill=bill, families=[f], ben={0: {"would_claim_uc": claim, **(ben or {})}}, hh={}, **k)


def test_named():
    L = []
    range_ = [0, 12000, 20000, 30000, 47410, 60000, 90000]
    old = {1: {"is_parent": True}}
    roles = {0: {"is_claimant_or_partner": True}, 1: {"is_claimant_or_partner": True}, 2: {"is_claimant_or_partner": False}}
    young = {0: {"is_parent": True}}
    for name, person in (("no flags", {}), ("older flagged", old), ("younger flagged", young), ("roles entered", roles)):
        L.append(f"35/55/10 younger's pay {range_} {name}: {bills([fam((35, 55, 10), (x,), person=person) for x in range_])}")
    L.append(f"universal credit, older flagged: {bills([fam((35, 55, 10), (x,), person=old) for x in range_], 'universal_credit')}")
    L.append(f"lone parent 45 flagged, 19 and 10, no pay: {bills([fam((45, 19, 10), (0,), person={0: dict(is_parent=True)})])}; 45 flagged with 24: {bills([fam((45, 24), (0,), person={0: dict(is_parent=True)})])}")
    # pay that varies: lone parent of three, 3,000 net in each of two months
    e = "uc_earned_income_before_work_allowance"
    a = "rate_relief_assessed_excess"
    three = lambda **b: fam((35, 10, 11, 12), (6000,), 3650, ben=b)
    L.append(f"three children 6,000 a year default | assessed 1384.20: {bills([three(), three(**{a: 1384.20})])}")
    L.append(f"  max {bills([three()], 'uc_maximum_amount')} allowance {bills([three()], 'uc_work_allowance')} earnings {bills([three()], e)}")
    dob = lambda d: fam((70,), (0,), 3650, claim=False, person={0: dict(date_of_birth=d)})
    L.append(f"born 30 Sep 1955, 1 Oct .. 6 Oct: {bills([dob(d) for d in (19550930, 19551001, 19551002, 19551003, 19551004, 19551005, 19551006)])} age 70 only {bills([fam((70,), (0,), 3650, claim=False)])}")
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
