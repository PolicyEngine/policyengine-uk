"""Throwaway: a 2014 pensioner on main."""

from policyengine_uk.tests import test_zz_tmp_lodgers as t


def test_early_pensioner():
    s = t.simulate(t.host_home(t.LODGER, host=t.PENSIONER), year=2014)
    s.calculate(t.HB_AMOUNT, 2014)
