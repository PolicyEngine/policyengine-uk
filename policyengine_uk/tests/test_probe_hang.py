import faulthandler
import time

from policyengine_uk.tests import test_pension_credit_housing_costs_by_clause as m


def test_probe():
    faulthandler.dump_traceback_later(420, exit=True)
    start = time.time()
    m.test_whole_simulation_in_the_tax_credit_years()
    faulthandler.cancel_dump_traceback_later()
    print("SECONDS", round(time.time() - start))
    assert 0
