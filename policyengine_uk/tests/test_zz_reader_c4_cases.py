"""Throwaway reading test: prints a packed table, never for merging."""

import pytest

from policyengine_uk.tests import test_zz_reader_c4 as z


def test_cases():
    z.CASES.update(z.cases())
    z.CASES.update(z.lodger_cases())
    pytest.fail(z.pack(z.collect([("c", k) for k in z.CASES])), pytrace=False)
