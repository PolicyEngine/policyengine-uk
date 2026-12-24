import cProfile, gc, io, pstats, time
from policyengine_uk import Simulation
from policyengine_uk.tests.test_prepared_baseline import local_data, LOWER_ALLOWANCE
import policyengine_uk.utils.prepared_baseline as h

def test_profile(tmp_path):
    path = local_data(tmp_path / "a.h5", gains=True)
    out = []
    def clock(name, f, n=2):
        for _ in range(n):
            t = time.perf_counter(); r = f(); out.append(f"{name} {time.perf_counter() - t:.2f}")
        return r
    clock("current law", lambda: Simulation(dataset=path))
    prepared = clock("prepare", lambda: Simulation.prepare_baseline(dataset=path))
    source = prepared._simulation
    clock("one clone", lambda: source.clone())
    clock("copy", lambda: h._independent_copy(source))
    clock("shared code", lambda: h._shared_code(source))
    clock("identity", lambda: h._identity(path, False, None, Simulation, Simulation._baseline_options, tuple(n for n, _ in prepared._identity.calendar_parameters)))
    clock("fresh", lambda: Simulation(dataset=path, scenario=LOWER_ALLOWANCE))
    clock("reused", lambda: Simulation(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared))
    gc.disable(); clock("copy without gc", lambda: h._independent_copy(source)); gc.enable()
    p = cProfile.Profile(); p.enable(); h._independent_copy(source); p.disable()
    s = io.StringIO(); pstats.Stats(p, stream=s).sort_stats("cumulative").print_stats(28)
    raise AssertionError("\nE  ".join(out + s.getvalue().splitlines()))
