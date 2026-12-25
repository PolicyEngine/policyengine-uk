"""Throwaway: stop after 17 minutes and say what has passed. Not for merging."""

import collections
import os
import threading
import time

START = time.time()
LIMIT = 1020
passed, other, running, spent = collections.Counter(), [], {}, collections.Counter()


def short(nodeid):
    return nodeid.replace("policyengine_uk/tests/", "")


def table(reason):
    print(f"\nWATCH {reason} at {time.time() - START:.0f} s: {sum(passed.values())} passed, {len(other)} other")
    print("DONE " + " ".join(f"{short(f)}:{n}" for f, n in sorted(passed.items())).replace("test_", ""))
    for line in other[:25]:
        print("OTHER " + line[:380])
    for n, t in list(running.items())[:20]:
        print(f"UNFINISHED {short(n)} {time.time() - t:.0f} s")
    print("LONGEST " + " ".join(f"{short(n)}={s:.0f}" for n, s in spent.most_common(12)), flush=True)


def pytest_configure(config):
    if hasattr(config, "workerinput"):
        return

    def stop():
        time.sleep(LIMIT)
        table("stopped")
        os._exit(3)

    threading.Thread(target=stop, daemon=True).start()


def pytest_runtest_logstart(nodeid, location):
    running[nodeid] = time.time()


def pytest_runtest_logreport(report):
    spent[report.nodeid] += report.duration
    if report.when == "call" and report.passed:
        passed[report.nodeid.split("::")[0]] += 1
    elif not report.passed:
        text = str(report.longrepr).strip().split("\n")
        other.append(f"{report.outcome} {short(report.nodeid)} {report.when}: " + " / ".join(x for x in text if x.startswith("E "))[:300] + " " + text[-1])
    if report.when == "teardown":
        running.pop(report.nodeid, None)


def pytest_unconfigure(config):
    if not hasattr(config, "workerinput"):
        table("finished")
