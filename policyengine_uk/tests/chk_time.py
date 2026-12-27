"""Seconds that one home alone takes for 2021-22. Throwaway."""
import json
import signal
import sys
import time

import numpy as np

from policyengine_uk import Simulation

from chk_draw import homes, situation


class TooLong(BaseException):
    pass


def stop(*_):
    raise TooLong()


def timed(which, reform=None, only=None):
    from chk_wcarers import carer_homes
    drawn = carer_homes(12, 1) if which == "w" else homes(12, 13, "carer")
    Simulation(situation=situation([homes(1, 1)[0]], 2021)).calculate("household_net_income", 2021)
    out = []
    for i, home in enumerate(drawn):
        if only is not None and i not in only:
            continue
        sim = Simulation(situation=situation([home], 2021), **({"reform": reform} if reform else {}))
        begin = time.time()
        signal.signal(signal.SIGALRM, stop)
        signal.alarm(120)
        try:
            net = f"{float(np.asarray(sim.calculate('household_net_income', 2021))[0]):.2f}"
        except (Exception, TooLong) as e:
            net = type(e).__name__
        finally:
            signal.alarm(0)
        out.append((i, round(time.time() - begin, 1), net))
    return out


if __name__ == "__main__":
    print(json.dumps(timed(*json.loads(sys.argv[1]))))
