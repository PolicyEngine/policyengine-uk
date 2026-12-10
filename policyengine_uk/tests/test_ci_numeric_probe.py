"""Model-free contracts for the bounded pytest notice helper."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import random
import signal
import subprocess
import sys
import time
import tomllib
from types import SimpleNamespace
import weakref

import pytest

HELPER = Path(__file__).with_name("_ci_numeric_probe.py")
PREFIX = "::notice title=PE numeric probe::"


def load_probe(path=HELPER):
    spec = importlib.util.spec_from_file_location("_probe_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def probe():
    return load_probe()


class Reporter:
    def __init__(self, fail_at=None):
        self.lines = []
        self.calls = 0
        self.fail_at = fail_at

    def write_line(self, line):
        self.calls += 1
        if self.calls == self.fail_at:
            raise RuntimeError("synthetic writer failure")
        self.lines.append(line)

    def flush(self):
        self.calls += 1
        if self.calls == self.fail_at:
            raise RuntimeError("synthetic flush failure")


class Manager:
    def __init__(self, reporter=None):
        self.plugins = {"terminalreporter": reporter or Reporter()}

    def getplugin(self, name):
        return self.plugins.get(name)

    def register(self, plugin, name):
        assert name not in self.plugins
        self.plugins[name] = plugin

    def unregister(self, plugin):
        for key, value in list(self.plugins.items()):
            if value is plugin:
                del self.plugins[key]


class Config:
    def __init__(self, *, shard=(6, 10), worker=False, reporter=None):
        self.pluginmanager = Manager(reporter)
        self.shard = shard
        if worker:
            self.workerinput = {}

    def getoption(self, name, default=None):
        return self.shard if name == "shard" else default


def start(probe, monkeypatch, *, config=None, clock=None, nonce=17):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    config = config or Config()
    clock = clock or (lambda: 0.0)
    observer = probe.NumericProbe(
        config, clock=clock, nonce_factory=lambda: nonce, peak_reader=lambda: None
    )
    session = SimpleNamespace(testscollected=4)
    loop = observer.pytest_runtestloop(session)
    next(loop)
    return observer, config, session, loop


def finish_loop(loop):
    with pytest.raises(StopIteration):
        next(loop)


def records(reporter):
    return [
        json.loads(line[len(PREFIX) :])
        for line in reporter.lines
        if line.startswith(PREFIX)
    ]


def record(probe):
    return {
        "v": 1,
        "invocation": 17,
        "seq": 1,
        "phase": 0,
        "elapsed_ms": 0,
        "collected": 4,
        "reports": 0,
        "passed": 0,
        "failed": 0,
        "skipped": 0,
        "exit": None,
        "rss_bytes": None,
        "rss_scope": 0,
        "role": 0,
        "worker_peak_rss_bytes": None,
        "worker_rss_reports": 0,
        "worker_peak_scope": 0,
    }


def test_format_rejects_non_numeric_and_private_fields(probe):
    good = record(probe)
    assert json.loads(probe.format_record(good)) == good
    for changed in (
        {"nodeid": "synthetic private field"},
        {"invocation": True},
        {"invocation": 0},
        {"invocation": 2**53},
        {"seq": 9},
        {"reports": -1},
        {"rss_bytes": 10},
        {"role": "synthetic"},
    ):
        with pytest.raises(ValueError):
            probe.format_record({**good, **changed})
    huge = {key: 2**63 - 1 for key in good}
    huge.update(
        v=1,
        invocation=2**53 - 1,
        seq=8,
        phase=2,
        role=1,
        exit=1,
        rss_scope=1,
        worker_peak_scope=2,
    )
    with pytest.raises(ValueError):
        probe.format_record(huge)


@pytest.mark.parametrize("flag", [None, "", "TRUE", "1", True])
def test_gate_rejects_non_actions_flag(probe, flag):
    assert not probe.target_enabled(flag, (6, 10))


@pytest.mark.parametrize(
    "shard", [None, [6, 10], (True, 10), (6,), (0, 10), (11, 10), (6, 9), (1, 10)]
)
def test_gate_rejects_wrong_shard(probe, shard):
    assert not probe.target_enabled("true", shard)


@pytest.mark.parametrize("shard", [(6, 10), (7, 10), (10, 10)])
def test_gate_accepts_only_target_shards(probe, shard):
    assert probe.target_enabled("true", shard)


@pytest.mark.parametrize(
    "value", [None, True, -1, 0.5, float("inf"), float("nan"), 2**63]
)
def test_bad_peak_is_unavailable(probe, value):
    assert probe.linux_peak_bytes(platform="linux", getter=lambda: value) is None


def test_linux_peak_units_and_non_linux_fallback(probe):
    assert probe.linux_peak_bytes(platform="linux", getter=lambda: 131072) == 134217728
    assert probe.linux_peak_bytes(platform="linux", getter=lambda: 0) == 0

    def forbidden():
        raise AssertionError("non-Linux must not read resource values")

    assert probe.linux_peak_bytes(platform="darwin", getter=forbidden) is None
    assert probe.linux_peak_bytes(platform="win32", getter=forbidden) is None
    assert probe.linux_peak_bytes(platform="linux", getter=forbidden) is None


def test_spacing_cap_nonce_and_reserved_final(probe, monkeypatch):
    now = [0.0]
    observer, config, session, loop = start(probe, monkeypatch, clock=lambda: now[0])
    reporter = config.pluginmanager.getplugin("terminalreporter")
    report = SimpleNamespace(when="call", outcome="passed")
    observer.pytest_runtest_logreport(report)
    assert len(records(reporter)) == 1
    now[0] = 179.999
    observer.pytest_runtest_logreport(report)
    assert len(records(reporter)) == 1
    now[0] = 180.0
    observer.pytest_runtest_logreport(report)
    for n in range(2, 20):
        now[0] = n * 180.0
        observer.pytest_runtest_logreport(report)
    assert len(records(reporter)) == 7
    finish_loop(loop)
    observer.pytest_sessionfinish(session, 0)
    observer.pytest_sessionfinish(session, 0)
    observer.pytest_unconfigure(config)
    found = records(reporter)
    assert len(found) == 8
    assert [r["seq"] for r in found] == list(range(1, 9))
    assert {r["invocation"] for r in found} == {17}
    assert found[-1]["phase"] == 2
    assert all(
        len(json.dumps(r, separators=(",", ":"), sort_keys=True).encode()) <= 384
        for r in found
    )
    assert observer.attempts == 8


def test_nonce_does_not_consume_model_rng_and_is_per_invocation(probe, monkeypatch):
    before = random.getstate()
    monkeypatch.setattr(probe.os, "urandom", lambda n: b"\x01" * n)
    assert 1 <= probe.public_nonce() < 2**53
    assert random.getstate() == before
    first, config, session, loop = start(probe, monkeypatch, nonce=101)
    first.pytest_sessionfinish(session, 0)
    finish_loop(loop)
    second, other, session2, loop2 = start(probe, monkeypatch, nonce=102)
    assert (
        records(config.pluginmanager.getplugin("terminalreporter"))[0]["invocation"]
        == 101
    )
    assert (
        records(other.pluginmanager.getplugin("terminalreporter"))[0]["invocation"]
        == 102
    )
    second.pytest_sessionfinish(session2, 0)
    finish_loop(loop2)


@pytest.mark.parametrize("failure", [1, 2, 3])
def test_uncertain_write_permanently_disables_without_retry(
    probe, monkeypatch, failure
):
    reporter = Reporter(fail_at=failure)
    observer, config, session, loop = start(
        probe, monkeypatch, config=Config(reporter=reporter)
    )
    calls = reporter.calls
    observer.pytest_runtest_logreport(SimpleNamespace(when="call", outcome="passed"))
    observer.pytest_sessionfinish(session, 1)
    observer.pytest_unconfigure(config)
    finish_loop(loop)
    assert reporter.calls == calls
    assert observer.attempts == 1
    assert observer.closed
    assert observer._config is observer._session is None


def test_report_reads_only_fixed_safe_attributes(probe, monkeypatch):
    class Report:
        when = "call"
        outcome = "passed"

        def __getattr__(self, name):
            if name == probe.WORKER_PEAK_ATTRIBUTE:
                return 134217728
            raise AssertionError("forbidden report field")

    observer, config, session, loop = start(probe, monkeypatch)
    observer.pytest_runtest_logreport(Report())
    assert observer.worker_peak == 134217728
    assert observer.worker_rss_reports == 1
    observer.pytest_sessionfinish(session, 0)
    finish_loop(loop)


@pytest.mark.parametrize(
    "part", ["clock", "nonce", "session", "report", "formatter", "lookup"]
)
def test_own_errors_do_not_escape_and_release_refs(probe, monkeypatch, part):
    def fail(*args, **kwargs):
        raise RuntimeError("synthetic own failure")

    now = fail if part == "clock" else lambda: 0.0
    config = Config()
    if part == "lookup":
        config.pluginmanager.getplugin = fail
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    observer = probe.NumericProbe(
        config,
        clock=now,
        nonce_factory=fail if part == "nonce" else lambda: 17,
        peak_reader=lambda: None,
    )
    if part == "formatter":
        monkeypatch.setattr(probe, "format_record", fail)
    if part == "session":

        class Session:
            @property
            def testscollected(self):
                return fail()

        session = Session()
    else:
        session = SimpleNamespace(testscollected=4)
    loop = observer.pytest_runtestloop(session)
    next(loop)
    if part == "report":

        class BadReport:
            @property
            def when(self):
                return fail()

        observer.pytest_runtest_logreport(BadReport())
    observer.pytest_sessionfinish(session, 1)
    observer.pytest_unconfigure(config)
    finish_loop(loop)
    assert observer.closed
    assert observer._config is observer._session is None
    assert observer._clock is observer._peak_reader is None


def test_original_hook_exception_and_control_signal_are_not_swallowed(
    probe, monkeypatch
):
    observer, config, session, loop = start(probe, monkeypatch)
    with pytest.raises(RuntimeError, match="original"):
        loop.throw(RuntimeError("original"))
    observer.pytest_unconfigure(config)

    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    observer = probe.NumericProbe(config, clock=interrupt)
    loop = observer.pytest_runtestloop(SimpleNamespace(testscollected=1))
    with pytest.raises(KeyboardInterrupt):
        next(loop)
    observer.pytest_unconfigure(config)


def test_registration_idempotency_and_owned_lifecycle(probe, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    config = Config()
    first = probe.register(config)
    assert probe.register(config) is first
    session = SimpleNamespace(testscollected=1)
    loop = first.pytest_runtestloop(session)
    next(loop)
    first.pytest_sessionfinish(session, 0)
    finish_loop(loop)
    first.pytest_unconfigure(config)
    assert config.pluginmanager.getplugin(probe.CONTROLLER_PLUGIN) is None
    second = probe.register(config)
    assert second is not first
    second.pytest_unconfigure(config)
    assert first._config is first._session is first._clock is first._peak_reader is None
    assert second._config is None

    class OwnedSession:
        testscollected = 1

    config2 = Config()
    observer, _, _, _ = start(probe, monkeypatch, config=config2)
    own = OwnedSession()
    observer._session = own
    ref = weakref.ref(own)
    observer.pytest_sessionfinish(own, 0)
    observer.pytest_unconfigure(config2)
    del own
    assert ref() is None


def source_bootstrap():
    root = HELPER.parents[2]
    if not (root / ".git").exists():
        return None
    manifest = root / "pyproject.toml"
    if not manifest.is_file():
        return None
    if tomllib.loads(manifest.read_text())["project"]["name"] != "policyengine-uk":
        return None
    path = root / "conftest.py"
    return path.read_text() if path.is_file() else None


FIXTURE_PLUGIN = """
import builtins
import json
import os
from pathlib import Path
import sys

def pytest_addoption(parser):
    parser.addoption("--shard", type=lambda s: tuple(map(int, s.split("/"))), default=None)

def pytest_sessionstart(session):
    observer = session.config.pluginmanager.getplugin("_pe_uk_numeric_probe")
    if observer is not None:
        builtins._probe_retained = getattr(builtins, "_probe_retained", []) + [observer]\n        nonce = 100 + len(builtins._probe_retained)\n        observer._nonce_factory = lambda: nonce
    worker = session.config.pluginmanager.getplugin("_pe_uk_worker_peak")
    if worker is not None:
        worker._peak_reader = lambda: 134217728

def pytest_sessionfinish(session, exitstatus):
    data = {
        "exit": int(exitstatus),
        "model_import": any(s.startswith(("policyengine_uk", "policyengine_core")) for s in sys.modules),
    }
    (Path.cwd() / ("trace-" + str(os.getpid()) + ".json")).write_text(json.dumps(data))
"""

SYNTHETIC_TESTS = """
import pytest
@pytest.fixture
def failed_setup():
    print("SYNTHETIC_SETUP_CANARY")
    raise RuntimeError("synthetic setup failure")
def test_pass():
    print("SYNTHETIC_PASS_CANARY")
def test_failure():
    assert False
def test_error(failed_setup):
    pass
@pytest.mark.skip(reason="synthetic")
def test_skip():
    pass
"""


def project(tmp_path, *, root_loader=None, helper=None):
    helper = helper or HELPER.read_bytes()
    target = tmp_path / "policyengine_uk" / "tests"
    target.mkdir(parents=True)
    (target / "_ci_numeric_probe.py").write_bytes(helper)
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    (tmp_path / "fixture_plugin.py").write_text(FIXTURE_PLUGIN)
    cases = tmp_path / "cases"
    cases.mkdir()
    (cases / "test_synthetic.py").write_text(SYNTHETIC_TESTS)
    if root_loader is not None:
        (tmp_path / "conftest.py").write_text(root_loader)
    else:
        # Explicit portable-helper contract; no unrelated/missing root lookup.
        (tmp_path / "portable_probe.py").write_text(
            "import importlib.util\nfrom pathlib import Path\n"
            "p=Path(__file__).parent/'policyengine_uk/tests/_ci_numeric_probe.py'\n"
            "s=importlib.util.spec_from_file_location('_portable_probe',p)\n"
            "m=importlib.util.module_from_spec(s)\ns.loader.exec_module(m)\n"
            "def pytest_configure(config): m.register(config)\n"
        )
    return tmp_path


def reap_isolated_process_group(proc):
    """Bound cleanup of the owned session, including an exited direct child."""
    try:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    finally:
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            finally:
                proc.communicate(timeout=5)
    deadline = time.monotonic() + 5
    while True:
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            return
        if time.monotonic() >= deadline:
            raise AssertionError("isolated process group did not finish")
        time.sleep(0.01)


def run_isolated(
    path,
    *,
    active=True,
    shard="6/10",
    xdist=False,
    capture="fd",
    color="no",
    cancel=False,
    inprocess=False,
):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONPATH": str(path),
        "TMPDIR": str(path),
    }
    if active:
        env["GITHUB_ACTIONS"] = "true"
    args = [
        "-q",
        "--color=" + color,
        "--capture=" + capture,
        "-p",
        "no:cacheprovider",
        "-p",
        "fixture_plugin",
        "--rootdir",
        str(path),
        "--confcutdir",
        str(path),
        "-c",
        str(path / "pytest.ini"),
    ]
    if not (path / "conftest.py").exists():
        args += ["-p", "portable_probe"]
    if shard is not None:
        args += ["--shard=" + shard]
    if xdist:
        args += ["-p", "xdist.plugin", "-n", "2"]
    if inprocess:
        script = (
            "import builtins,json,pytest\n"
            f"args={args!r}\n"
            "a=pytest.main(args);b=pytest.main(args)\n"
            "ps=builtins._probe_retained\n"
            "assert len(ps)==2 and ps[0] is not ps[1]\n"
            "assert all(p._config is p._session is p._clock is p._peak_reader is None for p in ps)\n"
            "assert a==b==0\n"
        )
        command = [sys.executable, "-B", "-c", script]
    else:
        command = [sys.executable, "-B", "-m", "pytest", *args]
    proc = subprocess.Popen(
        command,
        cwd=path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    original_error = None
    try:
        if cancel:
            deadline = time.monotonic() + 15
            while not (path / "ready").exists() and proc.poll() is None:
                if time.monotonic() > deadline:
                    raise AssertionError("isolated child did not become ready")
                time.sleep(0.01)
            assert (path / "ready").exists()
            os.killpg(proc.pid, signal.SIGTERM)
        out, err = proc.communicate(timeout=30)
        assert len(out) + len(err) < 500_000
        text = out.decode()
        found = []
        for line in text.splitlines():
            if "::notice" in line:
                assert line.startswith(PREFIX)
                found.append(json.loads(line[len(PREFIX) :]))
        assert all("SYNTHETIC" not in json.dumps(r) for r in found)
        traces = [json.loads(p.read_text()) for p in path.glob("trace-*.json")]
        assert all(not t["model_import"] for t in traces)
        return proc.returncode, text, found
    except BaseException as error:
        original_error = error
        raise
    finally:
        try:
            reap_isolated_process_group(proc)
        except BaseException:
            if original_error is None:
                raise
            original_error.add_note("bounded isolated process cleanup failed")


@pytest.mark.parametrize(
    "xdist,capture,color",
    [(False, "fd", "yes"), (False, "sys", "no"), (True, "fd", "yes")],
)
def test_actual_gate_autoload_and_outcomes(tmp_path, xdist, capture, color):
    loader = source_bootstrap()
    base = project(tmp_path / "base", root_loader=loader)
    observed = project(tmp_path / "observed", root_loader=loader)
    old, old_text, old_records = run_isolated(
        base, active=False, xdist=xdist, capture=capture, color=color
    )
    new, text, found = run_isolated(observed, xdist=xdist, capture=capture, color=color)
    assert old == new == 1
    assert not old_records
    assert len(found) == 2
    assert found[-1]["reports"] == 10
    assert found[-1]["failed"] == 2 and found[-1]["skipped"] == 1
    assert found[-1]["passed"] == 1
    assert "SYNTHETIC_PASS_CANARY" not in text
    assert found[-1]["invocation"] == found[0]["invocation"]
    if xdist:
        assert found[-1]["worker_peak_rss_bytes"] == 134217728
        assert found[-1]["worker_rss_reports"] == 10


@pytest.mark.parametrize(
    "active,shard", [(False, "6/10"), (True, None), (True, "1/10")]
)
def test_inactive_integrated_gates_emit_nothing(tmp_path, active, shard):
    path = project(tmp_path, root_loader=source_bootstrap())
    code, _, found = run_isolated(path, active=active, shard=shard)
    assert code == 1
    assert not found


def test_portable_sibling_helper_without_root(tmp_path):
    path = project(tmp_path)
    assert not (path / "conftest.py").exists()
    code, _, found = run_isolated(path)
    assert code == 1 and len(found) == 2


def test_actual_inprocess_lifecycle(tmp_path):
    path = project(tmp_path, root_loader=source_bootstrap())
    (path / "cases" / "test_synthetic.py").write_text("def test_pass(): pass\n")
    code, _, found = run_isolated(path, inprocess=True)
    assert code == 0
    assert len(found) == 4
    assert found[0]["invocation"] != found[2]["invocation"]


def test_cancel_preserves_signal_and_flushes_start(tmp_path):
    loader = source_bootstrap()
    results = []
    for active, name in [(False, "base"), (True, "observed")]:
        path = project(tmp_path / name, root_loader=loader)
        (path / "cases" / "test_synthetic.py").write_text(
            "from pathlib import Path\nimport time\n"
            "def test_sleep():\n    Path('ready').write_text('1')\n    time.sleep(30)\n"
        )
        results.append(run_isolated(path, active=active, cancel=True))
    assert results[0][0] == results[1][0] == -signal.SIGTERM
    assert not results[0][2]
    assert len(results[1][2]) == 1
    assert results[1][2][0]["phase"] == 0


@pytest.mark.parametrize("stage", ["spec", "module", "execute", "register"])
def test_source_loader_ordinary_errors_do_not_change_tests(probe, monkeypatch, stage):
    loader = source_bootstrap()
    if loader is None:
        # Wheels have no source-root loader; sibling contracts still run.
        assert callable(probe.register)
        return
    import types

    module = types.ModuleType("_loader_contract")
    module.__file__ = str(HELPER.parents[2] / "conftest.py")
    exec(compile(loader, module.__file__, "exec"), module.__dict__)

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic loader error")

    fake = SimpleNamespace(register=fail if stage == "register" else lambda c: None)
    loader_object = SimpleNamespace(
        exec_module=fail if stage == "execute" else lambda m: None
    )
    spec = SimpleNamespace(loader=loader_object)
    monkeypatch.setattr(
        module.util,
        "spec_from_file_location",
        fail if stage == "spec" else lambda *a: spec,
    )
    monkeypatch.setattr(
        module.util, "module_from_spec", fail if stage == "module" else lambda s: fake
    )
    module.pytest_configure(Config())


def test_source_loader_preserves_control_signals(probe, monkeypatch):
    loader = source_bootstrap()
    if loader is None:
        assert callable(probe.register)
        return
    import types

    module = types.ModuleType("_loader_interrupt")
    module.__file__ = str(HELPER.parents[2] / "conftest.py")
    exec(compile(loader, module.__file__, "exec"), module.__dict__)

    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(module.util, "spec_from_file_location", interrupt)
    with pytest.raises(KeyboardInterrupt):
        module.pytest_configure(Config())


@pytest.mark.parametrize("failure", [1, 2, 3])
def test_uncertain_final_write_does_not_retry(probe, monkeypatch, failure):
    observer, config, session, loop = start(probe, monkeypatch)
    reporter = config.pluginmanager.getplugin("terminalreporter")
    reporter.fail_at = reporter.calls + failure
    finish_loop(loop)
    observer.pytest_sessionfinish(session, 1)
    calls = reporter.calls
    observer.pytest_sessionfinish(session, 1)
    observer.pytest_unconfigure(config)
    assert reporter.calls == calls
    assert observer.attempts == 2
    assert observer.closed and observer._config is observer._session is None


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_worker_original_hook_error_propagates_and_releases(probe, monkeypatch, error):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    worker = probe.WorkerPeak(Config(worker=True))
    hook = worker.pytest_runtest_makereport(None, None)
    next(hook)

    def original():
        raise error("original hook outcome")

    with pytest.raises(error):
        hook.send(SimpleNamespace(get_result=original))
    assert worker.closed and worker._config is worker._peak_reader is None


def test_worker_adds_only_fixed_peak_attribute(probe, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    class Report:
        def __getattr__(self, name):
            raise AssertionError("worker must not inspect report fields")

    report = Report()
    worker = probe.WorkerPeak(Config(worker=True), peak_reader=lambda: 134217728)
    hook = worker.pytest_runtest_makereport(None, None)
    next(hook)
    with pytest.raises(StopIteration):
        hook.send(SimpleNamespace(get_result=lambda: report))
    assert getattr(report, probe.WORKER_PEAK_ATTRIBUTE) == 134217728
    worker.pytest_unconfigure(Config())


@pytest.mark.parametrize("worker_mode", [False, True])
def test_inactive_gate_does_not_call_own_readers(probe, monkeypatch, worker_mode):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    def forbidden():
        raise AssertionError("inactive gate must not read metrics")

    config = Config(shard=(1, 10), worker=worker_mode)
    if worker_mode:
        worker = probe.WorkerPeak(config, peak_reader=forbidden)
        hook = worker.pytest_runtest_makereport(None, None)
        next(hook)
        with pytest.raises(StopIteration):
            hook.send(SimpleNamespace(get_result=lambda: SimpleNamespace()))
        assert worker.closed
    else:
        observer = probe.NumericProbe(
            config, clock=forbidden, nonce_factory=forbidden, peak_reader=forbidden
        )
        hook = observer.pytest_runtestloop(SimpleNamespace(testscollected=1))
        next(hook)
        finish_loop(hook)
        assert observer.closed
        assert not records(config.pluginmanager.getplugin("terminalreporter"))


def test_registration_handles_own_manager_failure(probe, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    config = Config()

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic manager failure")

    config.pluginmanager.register = fail
    assert probe.register(config) is None


def test_option_error_is_nonintrusive(probe, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    config = Config()

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic option failure")

    config.getoption = fail
    observer = probe.NumericProbe(config)
    loop = observer.pytest_runtestloop(SimpleNamespace(testscollected=1))
    next(loop)
    finish_loop(loop)
    assert observer.closed and observer._config is None


@pytest.mark.parametrize(
    "failure", ["no-ready", "deadline", "interrupt", "communicate"]
)
def test_isolated_failure_always_reaps_owned_process_group(
    tmp_path, monkeypatch, failure
):
    state = {"group_alive": True, "reaped": False, "communications": 0}
    original = (
        KeyboardInterrupt("synthetic lifecycle interrupt")
        if failure == "interrupt"
        else subprocess.TimeoutExpired("synthetic command", 30)
    )

    class Child:
        pid = 424242
        returncode = None

        def poll(self):
            if failure == "no-ready":
                self.returncode = 0
                return 0
            return None

        def communicate(self, timeout):
            state["communications"] += 1
            if failure == "communicate" and state["communications"] == 1:
                raise original
            assert not state["group_alive"]
            self.returncode = -signal.SIGKILL
            state["reaped"] = True
            return b"", b""

        def kill(self):
            state["group_alive"] = False

    child = Child()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: child)

    def killpg(pid, sig):
        assert pid == child.pid
        if not state["group_alive"]:
            raise ProcessLookupError
        if sig != 0:
            state["group_alive"] = False

    monkeypatch.setattr(os, "killpg", killpg)
    times = iter([0, 16] if failure == "deadline" else [0, 0])
    monkeypatch.setattr(time, "monotonic", lambda: next(times, 16))

    def sleep(seconds):
        if failure == "interrupt":
            raise original
        raise AssertionError("mocked failure must not wait")

    monkeypatch.setattr(time, "sleep", sleep)
    expected = (
        KeyboardInterrupt
        if failure == "interrupt"
        else subprocess.TimeoutExpired
        if failure == "communicate"
        else AssertionError
    )
    with pytest.raises(expected) as caught:
        run_isolated(tmp_path, cancel=failure != "communicate")
    if failure in ("interrupt", "communicate"):
        assert caught.value is original
    assert state["reaped"]
    assert not state["group_alive"]
