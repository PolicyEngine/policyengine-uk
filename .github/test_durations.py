"""Measure the slowest Python tests from CI logs, for shard_durations.toml.

The shards of the Test job run with ``pytest -v -n``, so each finished test
logs a line such as::

    2026-10-24T10:57:20.4034260Z [gw0] [  0%] PASSED path.py::test_name

GitHub stamps every line with the time it was written. A pytest-xdist worker
runs one test at a time, so the time between two consecutive lines from the
same worker is the second test's duration, set-up and tear-down included.
This reads the logs of one or more shard jobs, saved with::

    gh run view RUN --log --job JOB > RUN-K.log

    python .github/test_durations.py ordinary/*.log --dataset-logs data/*.log

Average each test's duration over the logs it appears in. For the dataset
shards, count every test towards its file, including short tests that share
an expensive fixture.

Standard library only, like the other scripts here.
"""

import argparse
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime

LINE = re.compile(
    r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z "
    r"\[(gw\d+)\] \[\s*\d+%\] (?:PASSED|FAILED|SKIPPED|XFAIL|XPASS|ERROR) (.+?)"
    # The job's once-a-minute memory report can land on the same line. It
    # counts MiB; logs from before November 2026 label it MB.
    r"(?: memory: \d+ Mi?B used, \d+ Mi?B available)? *$"
)
# pytest-xdist logs this once its workers are up; a worker's first test is
# timed from here.
START = re.compile(
    r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z "
    r"(?:created: \d+/\d+ workers?|\d+ workers? \[\d+ items?\])"
)


def _time(stamp: str) -> datetime:
    # Seven fractional digits: datetime reads at most six.
    whole, _, fraction = stamp.partition(".")
    return datetime.fromisoformat(f"{whole}.{(fraction + '000000')[:6]}")


def durations(lines) -> dict[str, float]:
    """Each test's duration in seconds in one shard's log."""
    start = None
    last = {}
    found = {}
    for line in lines:
        if start is None and (match := START.search(line)):
            start = _time(match[1])
        if match := LINE.search(line):
            stamp, worker, nodeid = _time(match[1]), match[2], match[3]
            # Wheel logs include the runner's path to the installed package.
            nodeid = re.sub(
                r"^[^:]*?/site-packages/(?=policyengine_uk/tests/)", "", nodeid
            )
            previous = last.get(worker, start or stamp)
            found[nodeid] = (stamp - previous).total_seconds()
            last[worker] = stamp
    return found


def mean_durations(paths):
    seen = defaultdict(list)
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as log:
            for nodeid, seconds in durations(log).items():
                seen[nodeid].append(seconds)
    mean = {nodeid: statistics.mean(values) for nodeid, values in seen.items()}
    total = sum(mean.values()) / 60
    print(f"# {len(mean)} tests, {total:.0f} worker-minutes", file=sys.stderr)
    return mean


def print_table(name, times, minimum=0):
    print(f"[{name}]")
    for nodeid, seconds in sorted(times.items(), key=lambda item: (-item[1], item[0])):
        if seconds < minimum:
            break
        key = nodeid.replace("\\", "\\\\").replace('"', '\\"')
        print(f'"{key}" = {round(seconds)}')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("logs", nargs="+", help="logs of ordinary shards")
    parser.add_argument("--dataset-logs", nargs="+", help="logs of dataset shards")
    parser.add_argument("--min-seconds", type=float, default=20)
    args = parser.parse_args(argv)
    print_table("seconds", mean_durations(args.logs), args.min_seconds)
    if args.dataset_logs:
        files = defaultdict(float)
        for nodeid, seconds in mean_durations(args.dataset_logs).items():
            files[nodeid.partition("::")[0]] += seconds
        print()
        print_table("dataset_seconds", files)
    return 0


if __name__ == "__main__":
    sys.exit(main())
