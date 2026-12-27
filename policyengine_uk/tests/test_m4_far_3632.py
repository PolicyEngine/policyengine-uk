"""Throwaway: 17-year-olds and couples far apart in age, entered as couples. Not for merging."""

import base64
import gzip
import json

from policyengine_uk.tests import test_m4_measure_3632 as base

p, SC = base.p, base.SC
MORE = {}
BOTH = dict(is_claimant_or_partner=True)
ESA = dict(esa_income=4_800)
base.CASES.clear()
for tag, pair in {
    "17-17w-FT": [p(17, 20, False, **BOTH), p(17, sc=True, **BOTH)],
    "17-17w-TF": [p(17, 20, True, **BOTH), p(17, sc=False, **BOTH)],
    "19w-17-FT": [p(19, 20, False, **BOTH), p(17, sc=True, **BOTH)],
    "19w-17-TF": [p(19, 20, True, **BOTH), p(17, sc=False, **BOTH)],
    "19-17-blank": [p(19, **BOTH), p(17, **BOTH)],
    "18w-17-blank": [p(18, 20, **BOTH), p(17, **BOTH)],
    "45w-22-FT": [p(45, 20, False, **BOTH), p(22, sc=True, **BOTH)],
    "45w-22-TF": [p(45, 20, True, **BOTH), p(22, sc=False, **BOTH)],
    "75-50": [p(75, **BOTH), p(50, **BOTH)],
}.items():
    base.tenant(f"far-{tag}", pair, (2016, 2018, 2022, 2025, 2027), "EN", **ESA)
MORE.update(base.CASES)
base.CASES.clear()
for kind, unit in (("jsa", dict(jsa_income=2_300)), ("esa", ESA)):
    for tag, pair in {
        "45w-22": [p(45, 20, **BOTH), p(22, **BOTH)],
        "85w-60": [p(85, 20, **BOTH), p(60, **BOTH)],
        "19w-17": [p(19, 20, **BOTH), p(17, **BOTH)],
    }.items():
        host = [(pair, unit)]
        base.lodger(f"nd-{kind}-{tag}-far", host, (2015, 2019, 2025), "EN")
MORE.update(base.CASES)
HOSTS = [key for key in MORE if key.startswith("nd-")]
for key in HOSTS:
    MORE[key][2][0][0][0]["is_claimant_or_partner"] = True


def test_more():
    base.CASES.clear()
    base.CASES.update(MORE)
    found = {}
    with base.get_context("fork").Pool(4) as pool:
        for rows in pool.imap(base.work, base.groups()):
            found.update(rows)
    text = base64.b64encode(gzip.compress(json.dumps(found).encode(), 9)).decode()
    lines = [text[i : i + 380] for i in range(0, len(text), 380)]
    print(f"@@LINES {len(lines)} households {len(found)}")
    for i, line in enumerate(lines):
        print(f"@{i:03d}{line}")
    raise AssertionError("printed")
