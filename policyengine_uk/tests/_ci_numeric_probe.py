"""Bounded numeric pytest diagnostics; no model imports or test-control changes.

The records describe one controller invocation. Peaks describe calling processes,
not current or process-tree RSS, and cannot establish an OOM event.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from collections.abc import Callable

import pytest

CONTROLLER_PLUGIN = "_pe_uk_numeric_probe"
WORKER_PLUGIN = "_pe_uk_worker_peak"
WORKER_PEAK_ATTRIBUTE = "_pe_uk_ci_numeric_peak_rss_bytes"
NOTICE_PREFIX = "::notice title=PE numeric probe::"
MAX_RECORDS = 8
MAX_BODY_BYTES = 384
MIN_INTERVAL_MS = 180_000
MAX_NUMBER = 2**63 - 1
MAX_INVOCATION = 2**53 - 1
_FIELDS = {
    "v",
    "invocation",
    "seq",
    "phase",
    "elapsed_ms",
    "collected",
    "reports",
    "passed",
    "failed",
    "skipped",
    "exit",
    "rss_bytes",
    "rss_scope",
    "role",
    "worker_peak_rss_bytes",
    "worker_rss_reports",
    "worker_peak_scope",
}
_NULLABLE = {"collected", "exit", "rss_bytes", "worker_peak_rss_bytes"}


def target_enabled(actions_flag: object, shard: object) -> bool:
    """Activate only the three explicitly selected GitHub Actions shards."""
    if type(actions_flag) is not str or actions_flag != "true":
        return False
    if type(shard) is not tuple or len(shard) != 2:
        return False
    index, total = shard
    return (
        type(index) is int
        and type(total) is int
        and total == 10
        and index in (6, 7, 10)
    )


def _configured_target(config) -> bool:
    return target_enabled(
        os.environ.get("GITHUB_ACTIONS"), config.getoption("shard", default=None)
    )


def _peak(value: object) -> int | None:
    return value if type(value) is int and 0 <= value <= MAX_NUMBER else None


def linux_peak_bytes(
    *, platform: str | None = None, getter: Callable[[], object] | None = None
) -> int | None:
    """Read own Linux peak RSS in bytes; unsupported or bad readings are null.

    Linux getrusage(2) defines RUSAGE_SELF.ru_maxrss in KiB, for the calling
    process and all its threads: https://man7.org/linux/man-pages/man2/getrusage.2.html
    """
    if (sys.platform if platform is None else platform) != "linux":
        return None
    try:
        if getter is None:
            import resource

            kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        else:
            kib = getter()
        if (
            type(kib) not in (int, float)
            or not math.isfinite(kib)
            or kib < 0
            or int(kib) != kib
        ):
            return None
        return _peak(int(kib) * 1024)
    except Exception:
        return None


def public_nonce() -> int:
    """Create a bounded public grouping value without consuming model RNGs."""
    return (int.from_bytes(os.urandom(7), "big") & MAX_INVOCATION) or 1


def format_record(record: dict[str, int | None]) -> str:
    """Reject every field/value outside the fixed numeric disclosure schema."""
    if type(record) is not dict or set(record) != _FIELDS:
        raise ValueError("numeric probe schema")
    for key, value in record.items():
        if value is None and key in _NULLABLE:
            continue
        if type(value) is not int or not 0 <= value <= MAX_NUMBER:
            raise ValueError("numeric probe value")
    if record["v"] != 1 or not 1 <= record["invocation"] <= MAX_INVOCATION:
        raise ValueError("numeric probe version or invocation")
    if not 1 <= record["seq"] <= MAX_RECORDS:
        raise ValueError("numeric probe sequence")
    if record["phase"] not in (0, 1, 2) or record["role"] not in (0, 1):
        raise ValueError("numeric probe phase or role")
    if record["exit"] is not None and record["exit"] not in range(6):
        raise ValueError("numeric probe exit")
    if record["rss_scope"] not in (0, 1) or record["worker_peak_scope"] not in (0, 2):
        raise ValueError("numeric probe peak scope")
    if (record["rss_bytes"] is None) != (record["rss_scope"] == 0):
        raise ValueError("numeric probe own peak availability")
    if (record["worker_peak_rss_bytes"] is None) != (record["worker_peak_scope"] == 0):
        raise ValueError("numeric probe worker peak availability")
    if (record["worker_peak_rss_bytes"] is None) != (record["worker_rss_reports"] == 0):
        raise ValueError("numeric probe worker coverage")
    text = json.dumps(record, separators=(",", ":"), sort_keys=True)
    if len(text.encode("utf-8")) > MAX_BODY_BYTES:
        raise ValueError("numeric probe body size")
    return text


def _number(value: object) -> int:
    if type(value) is not int or not 0 <= value <= MAX_NUMBER:
        raise ValueError("numeric probe counter")
    return value


def _instant(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("numeric probe clock")
    return float(value)


def _unregister(config, plugin) -> None:
    try:
        config.pluginmanager.unregister(plugin=plugin)
    except Exception:
        pass


class NumericProbe:
    """Observe safe report counters and process peaks without retaining reports."""

    def __init__(
        self,
        config,
        *,
        clock: Callable[[], float] = time.monotonic,
        nonce_factory: Callable[[], int] = public_nonce,
        peak_reader: Callable[[], int | None] = linux_peak_bytes,
    ):
        self._config = config
        self._session = None
        self._clock = clock
        self._nonce_factory = nonce_factory
        self._peak_reader = peak_reader
        self._started = None
        self._last_ms = None
        self._active = False
        self._final_attempted = False
        self.closed = False
        self.attempts = 0
        self.invocation = None
        self.role = 0
        self.reports = self.passed = self.failed = self.skipped = 0
        self.worker_peak = None
        self.worker_rss_reports = 0

    def close(self) -> None:
        self.closed = True
        self._active = False
        self._config = self._session = None
        self._clock = self._nonce_factory = self._peak_reader = None

    def _start(self, session) -> None:
        completed = False
        try:
            if self.closed:
                return
            if not _configured_target(self._config):
                self.close()
                return
            self._session = session
            self.role = int(bool(self._config.getoption("numprocesses", default=None)))
            invocation = self._nonce_factory()
            if type(invocation) is not int or not 1 <= invocation <= MAX_INVOCATION:
                raise ValueError("numeric probe invocation")
            self.invocation = invocation
            self._started = _instant(self._clock())
            self._active = True
            self._emit(0)
            completed = True
        except Exception:
            self.close()
        finally:
            if not completed:
                self.close()

    def _emit(self, phase: int, *, final: bool = False, exit_code=None) -> None:
        if self.closed or not self._active:
            return
        try:
            if final:
                if self._final_attempted:
                    return
                self._final_attempted = True
                if self.attempts >= MAX_RECORDS:
                    return
            elif self.attempts >= MAX_RECORDS - 1:
                return
            elapsed = _instant(self._clock()) - self._started
            if elapsed < 0:
                raise ValueError("numeric probe clock order")
            elapsed_ms = _number(int(elapsed * 1000))
            if (
                not final
                and self._last_ms is not None
                and elapsed_ms - self._last_ms < MIN_INTERVAL_MS
            ):
                return
            # Count before formatting/writing: uncertain delivery never retries.
            self.attempts += 1
            collected = _number(self._session.testscollected)
            try:
                own_peak = _peak(self._peak_reader())
            except Exception:
                own_peak = None
            record = {
                "v": 1,
                "invocation": self.invocation,
                "seq": self.attempts,
                "phase": phase,
                "elapsed_ms": elapsed_ms,
                "collected": collected,
                "reports": self.reports,
                "passed": self.passed,
                "failed": self.failed,
                "skipped": self.skipped,
                "exit": exit_code,
                "rss_bytes": own_peak,
                "rss_scope": 0 if own_peak is None else 1,
                "role": self.role,
                "worker_peak_rss_bytes": self.worker_peak,
                "worker_rss_reports": self.worker_rss_reports,
                "worker_peak_scope": 0 if self.worker_peak is None else 2,
            }
            body = format_record(record)
            reporter = self._config.pluginmanager.getplugin("terminalreporter")
            if reporter is None:
                raise ValueError("numeric probe terminal unavailable")
            reporter.write_line("")
            reporter.write_line(NOTICE_PREFIX + body)
            reporter.flush()
            self._last_ms = elapsed_ms
        except Exception:
            self.close()

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtestloop(self, session):
        self._start(session)
        yield

    @pytest.hookimpl(trylast=True)
    def pytest_runtest_logreport(self, report) -> None:
        if self.closed or not self._active:
            return
        try:
            phase, outcome = report.when, report.outcome
            if type(phase) is not str or phase not in ("setup", "call", "teardown"):
                raise ValueError("numeric probe report phase")
            if type(outcome) is not str or outcome not in (
                "passed",
                "failed",
                "skipped",
            ):
                raise ValueError("numeric probe report outcome")
            peak = _peak(getattr(report, WORKER_PEAK_ATTRIBUTE, None))
            if peak is not None:
                self.worker_rss_reports += 1
                self.worker_peak = (
                    peak if self.worker_peak is None else max(self.worker_peak, peak)
                )
            self.reports += 1
            if outcome == "failed":
                self.failed += 1
            elif outcome == "skipped":
                self.skipped += 1
            elif phase == "call":
                self.passed += 1
            self._emit(1)
        except Exception:
            self.close()

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session, exitstatus) -> None:
        try:
            if type(exitstatus) is int or isinstance(exitstatus, pytest.ExitCode):
                self._emit(2, final=True, exit_code=int(exitstatus))
            else:
                self.close()
        except Exception:
            self.close()
        finally:
            self.close()

    def pytest_unconfigure(self, config) -> None:
        self.close()
        _unregister(config, self)


class WorkerPeak:
    """Attach only the calling worker's validated peak scalar to a fresh report."""

    def __init__(self, config, *, peak_reader=linux_peak_bytes):
        self._config = config
        self._peak_reader = peak_reader
        self._active = None
        self.closed = False

    def close(self) -> None:
        self.closed = True
        self._config = self._peak_reader = None

    @pytest.hookimpl(hookwrapper=True, trylast=True)
    def pytest_runtest_makereport(self, item, call):
        outcome = yield
        # Original pytest/plugin exceptions and control signals propagate.
        report_ready = False
        try:
            report = outcome.get_result()
            report_ready = True
        finally:
            if not report_ready:
                self.close()
        try:
            if self.closed:
                return
            if self._active is None:
                self._active = _configured_target(self._config)
            if not self._active:
                self.close()
                return
            try:
                peak = _peak(self._peak_reader())
            except Exception:
                peak = None
            setattr(report, WORKER_PEAK_ATTRIBUTE, peak)
        except Exception:
            self.close()

    def pytest_sessionfinish(self, session, exitstatus) -> None:
        self.close()

    def pytest_unconfigure(self, config) -> None:
        self.close()
        _unregister(config, self)


def register(config):
    """Idempotently register dormant, invocation-owned controller/worker hooks."""
    plugin = None
    try:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            return None
        worker = hasattr(config, "workerinput")
        name = WORKER_PLUGIN if worker else CONTROLLER_PLUGIN
        existing = config.pluginmanager.getplugin(name)
        if existing is not None:
            return existing
        plugin = WorkerPeak(config) if worker else NumericProbe(config)
        config.pluginmanager.register(plugin, name=name)
        return plugin
    except Exception:
        if plugin is not None:
            plugin.close()
        return None
