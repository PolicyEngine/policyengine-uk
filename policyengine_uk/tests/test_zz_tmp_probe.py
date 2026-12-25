"""Throwaway: figures of the reviewer's households and a few more."""
import numpy as np
import pytest
from policyengine_uk.tests.test_severe_disability_premium_lodgers import *
from policyengine_uk.tests.test_severe_disability_premium_lodgers import (
    CLAIM, HB_BEFORE, HOST, LODGER, OUTPUTS, PATIENT, PENSIONER, couple_with_a_patient, first, host_home, simulate, without,
)

for _n in [n for n in dir() if n.startswith("test_")]:
    del globals()[_n]


def test_print():
    out = []

    def show(label, *homes, year=2025, **o):
        s = simulate(*homes, year=year, **o)
        out.append(f"Error: {label} {year}: " + str([round(first(s, n, year), 2) for n in OUTPUTS]))

    other = ([([dict(age=50)], CLAIM), ([dict(age=30, pays_rent_to_householder=True)], CLAIM)], {})
    for y in (2025, 2026, 2027):
        show("R1 alone", host_home(LODGER), year=y)
        show("R1 beside", host_home(LODGER), other, year=y)
        show("R2 partner", host_home(dict(age=30, pays_rent_to_householder=True), dict(age=29)), year=y)
    show("R3 pension 5000", host_home(LODGER, host=PENSIONER, pension_age_severe_disability_premium=5000))
    show("R4 hospital 5000", couple_with_a_patient(LODGER, severe_disability_premium=5000))
    for pay in (-1, 0, 0.004, 0.01):
        show(f"pay {pay}", host_home(dict(age=30, rent_paid_as_lodger=pay)))
    for off in ("severe_disability_premium", HB_BEFORE):
        show("no lodger, patient, off " + off, couple_with_a_patient(), reform=without(off))
        show("lodger, patient, off " + off, couple_with_a_patient(LODGER), reform=without(off))
    show("body lone parent", ([([HOST, dict(age=3)], {}), ([LODGER], {})], {}))
    show("body lone parent, PIP only", ([([dict(age=40, pip_dl_category="STANDARD"), dict(age=3)], {}), ([LODGER], {})], {}))
    raise AssertionError("\n" + "\n".join(out))
